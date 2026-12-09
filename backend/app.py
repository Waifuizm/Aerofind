from botocore.config import Config

import os, io, uuid, hmac, secrets, click
import boto3

from PIL import Image, UnidentifiedImageError
from dotenv import load_dotenv
from flask import Flask, request, jsonify, session
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import URL, text
from werkzeug.security import (
    generate_password_hash,
    check_password_hash
)
from functools import wraps

load_dotenv()

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.environ['SECRET_KEY'],

    SQLALCHEMY_DATABASE_URI=URL.create(
        'mysql+pymysql',
        username=os.environ['DB_USER'],
        password=os.environ['DB_PASSWORD'],
        host=os.environ['DB_HOST'],
        port=int(os.getenv('DB_PORT', '3306')),
        database=os.environ['DB_NAME']
    ),

    SQLALCHEMY_TRACK_MODIFICATIONS=False,
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Lax',
    SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE') == '1'
)
if os.getenv('DB_SSL_CA'):
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'connect_args': {
            'ssl_ca': os.environ['DB_SSL_CA'],
            'ssl_verify_cert': True,
            'ssl_verify_identity': True
        }
    }
db = SQLAlchemy(app)


@app.get('/api/health')
def health():
    db.session.execute(text('SELECT 1'))
    return jsonify(status='ok')


@app.cli.command('create-admin')
@click.argument('email')
@click.password_option()
def create_admin(email, password):
    db.session.execute(text("""
        INSERT INTO users
        (full_name, email, password_hash, role)
        VALUES ('Demo Admin', :e, :p, 'admin')
    """), {
        'e': email.lower(),
        'p': generate_password_hash(password)
    })

    db.session.commit()
    click.echo('Admin created')


def staff_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):

        if not session.get('user_id'):
            return jsonify(error='Unauthorized'), 401

        if request.method not in ('GET', 'HEAD', 'OPTIONS'):
            token = request.headers.get('X-CSRF-Token', '')

            if not hmac.compare_digest(
                token, session.get('csrf', 'missing')
            ):
                return jsonify(error='Invalid CSRF token'), 403

        return fn(*args, **kwargs)

    return wrapped


@app.post('/api/login')
def login():
    data = request.get_json(silent=True) or {}

    user = db.session.execute(text("""
        SELECT * FROM users
        WHERE email = :e
    """), {
        'e': str(data.get('email', '')).lower()
    }).mappings().first()

    if not user or not check_password_hash(
        user['password_hash'],
        str(data.get('password', ''))
    ):
        return jsonify(error='Invalid credentials'), 401

    session.clear()
    session['user_id'] = user['id']
    session['csrf'] = secrets.token_hex(32)

    return jsonify(
        message='Login successful',
        csrf_token=session['csrf']
    )


@app.post('/api/logout')
@staff_required
def logout():
    session.clear()
    return jsonify(message='Logged out')


STATUSES = ('Lost', 'Found', 'Returned')


@app.get('/api/categories')
@staff_required
def categories():
    rows = db.session.execute(text(
        'SELECT id, name FROM categories ORDER BY id'
    ))

    return jsonify([dict(r) for r in rows.mappings()])


@app.get('/api/items')
@staff_required
def list_items():
    sql = """
        SELECT i.*, c.name AS category
        FROM items i
        JOIN categories c ON i.category_id = c.id
        WHERE 1=1
    """

    params = {}

    q = request.args.get('q', '').strip()
    status = request.args.get('status', '')
    category = request.args.get('category_id', type=int)

    if q:
        sql += ' AND (i.item_name LIKE :q OR i.location LIKE :q)'
        params['q'] = '%' + q + '%'

    if status:
        if status not in STATUSES:
            return jsonify(error='Invalid status'), 400

        sql += ' AND i.status = :status'
        params['status'] = status

    if category is not None:
        sql += ' AND i.category_id = :category'
        params['category'] = category

    sql += ' ORDER BY i.id DESC LIMIT 200'

    rows = db.session.execute(text(sql), params).mappings()

    items = [dict(r) for r in rows]

    bucket = os.getenv('S3_BUCKET')

    if bucket:
        for item in items:
            if item.get('image_key'):
                item['image_url'] = s3().generate_presigned_url(
                    'get_object',
                    Params={
                        'Bucket': bucket,
                        'Key': item['image_key']
                    },
                    ExpiresIn=300
                )

    return jsonify(items)


@app.get('/api/items/<int:item_id>')
@staff_required
def item_detail(item_id):
    row = db.session.execute(
        text('SELECT i.*, c.name AS category FROM items i JOIN categories c ON i.category_id = c.id WHERE i.id = :id'),
        {'id': item_id}
    ).mappings().first()

    if row is None:
        return jsonify(error='Item not found'), 404

    result = dict(row)

    if result['image_key'] and os.getenv('S3_BUCKET'):
        result['image_url'] = s3().generate_presigned_url(
            'get_object',
            Params={
                'Bucket': os.environ['S3_BUCKET'],
                'Key': result['image_key']
            },
            ExpiresIn=300
        )

    return jsonify(result)


def item_data():
    data = request.get_json(silent=True) or {}

    result = {
        k: str(data.get(k) or '').strip()
        for k in (
            'item_name',
            'description',
            'location',
            'status',
            'reporter_name',
            'reporter_email'
        )
    }

    try:
        result['category_id'] = int(data.get('category_id'))
    except (ValueError, TypeError):
        raise ValueError('Invalid category')

    limits = {
        'item_name': 150,
        'location': 150,
        'reporter_name': 100,
        'reporter_email': 150,
        'description': 5000
    }

    if any(len(result[k]) > v for k, v in limits.items()):
        raise ValueError('Input too long')

    if not result['item_name'] or not result['location']:
        raise ValueError('Name and location required')

    if result['status'] not in STATUSES:
        raise ValueError('Invalid status')

    category = db.session.execute(
        text('SELECT id FROM categories WHERE id=:id'),
        {'id': result['category_id']}
    ).first()

    if not category:
        raise ValueError('Unknown category')

    return result


@app.post('/api/items')
@staff_required
def create_item():
    try:
        data = item_data()
    except ValueError as e:
        return jsonify(error=str(e)), 400

    data['created_by'] = session['user_id']

    result = db.session.execute(text("""
        INSERT INTO items (
            item_name,
            description,
            location,
            status,
            category_id,
            reporter_name,
            reporter_email,
            created_by
        )
        VALUES (
            :item_name,
            :description,
            :location,
            :status,
            :category_id,
            :reporter_name,
            :reporter_email,
            :created_by
        )
    """), data)

    item_id = result.lastrowid

    db.session.commit()

    return jsonify(
        id=item_id,
        message='Item created'
    ), 201


@app.put('/api/items/<int:item_id>')
@staff_required
def edit_item(item_id):
    try:
        data = item_data()
    except ValueError as e:
        return jsonify(error=str(e)), 400

    if not exists(item_id):
        return jsonify(error='Item not found'), 404

    data['id'] = item_id

    db.session.execute(text("""
        UPDATE items SET
            item_name = :item_name,
            description = :description,
            location = :location,
            status = :status,
            category_id = :category_id,
            reporter_name = :reporter_name,
            reporter_email = :reporter_email
        WHERE id = :id
    """), data)

    db.session.commit()

    return jsonify(message='Item updated')


def exists(item_id):
    return db.session.execute(
        text('SELECT id FROM items WHERE id=:id'),
        {'id': item_id}
    ).first() is not None


@app.patch('/api/items/<int:item_id>/status')
@staff_required
def update_status(item_id):
    data = request.get_json(silent=True) or {}

    if data.get('status') not in STATUSES:
        return jsonify(error='Invalid status'), 400

    if not exists(item_id):
        return jsonify(error='Item not found'), 404

    db.session.execute(
        text('UPDATE items SET status=:s WHERE id=:id'),
        {
            's': data['status'],
            'id': item_id
        }
    )

    db.session.commit()

    return jsonify(message='Status updated')


@app.delete('/api/items/<int:item_id>')
@staff_required
def delete_item(item_id):

    if not exists(item_id):
        return jsonify(error='Item not found'), 404

    db.session.execute(
        text('DELETE FROM items WHERE id=:id'),
        {'id': item_id}
    )

    db.session.commit()

    return jsonify(message='Item deleted')


@app.get('/api/statistics')
@staff_required
def statistics():
    counts = {s: 0 for s in STATUSES}

    rows = db.session.execute(text(
        'SELECT status, COUNT(*) AS n FROM items GROUP BY status'
    ))

    for row in rows:
        counts[row.status] = row.n

    return jsonify(
        total=sum(counts.values()),
        **counts
    )


def s3():
    return boto3.client(
        's3',
        region_name='eu-north-1',
        endpoint_url='https://s3.eu-north-1.amazonaws.com',
        config=Config(
            signature_version='s3v4',
            s3={'addressing_style': 'virtual'}
        )
    )


@app.post('/api/upload')
@staff_required
def upload():
    bucket = os.getenv('S3_BUCKET')

    if not bucket:
        return jsonify(error='S3 not configured'), 503

    item_id = request.form.get('item_id', type=int)

    if not item_id or not exists(item_id):
        return jsonify(error='Item not found'), 404

    file = request.files.get('file')

    if not file:
        return jsonify(error='File required'), 400

    try:
        image = Image.open(file.stream)

        if image.format not in ('JPEG', 'PNG'):
            return jsonify(error='Use JPEG or PNG'), 400

        if image.width * image.height > 20000000:
            return jsonify(error='Image too large'), 400

        image = image.convert('RGB')

        buffer = io.BytesIO()

        image.save(
            buffer,
            format='JPEG',
            quality=85
        )

    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError
    ):
        return jsonify(error='Invalid image'), 400

    key = 'uploads/' + uuid.uuid4().hex + '.jpg'

    s3().put_object(
        Bucket=bucket,
        Key=key,
        Body=buffer.getvalue(),
        ContentType='image/jpeg'
    )

    db.session.execute(
        text('UPDATE items SET image_key=:k WHERE id=:id'),
        {
            'k': key,
            'id': item_id
        }
    )

    db.session.commit()

    return jsonify(image_key=key), 201


@app.errorhandler(413)
def too_large(error):
    return jsonify(error='File too large'), 413
