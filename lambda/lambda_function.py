import io
import logging
from pathlib import PurePosixPath
from urllib.parse import unquote_plus

import boto3
from PIL import Image, ImageOps

s3 = boto3.client("s3")
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

UPLOAD_PREFIX = "uploads/"
THUMBNAIL_PREFIX = "thumbnails/"
MAX_IMAGE_BYTES = 15 * 1024 * 1024
MAX_IMAGE_PIXELS = 20_000_000
THUMBNAIL_SIZE = (400, 400)


def create_thumbnail(image_data):
    with Image.open(io.BytesIO(image_data)) as image:
        if image.width * image.height > MAX_IMAGE_PIXELS:
            raise ValueError("Image exceeds the 20 megapixel limit")

        # A square size limit lets us apply EXIF orientation after resizing.
        image.thumbnail(THUMBNAIL_SIZE, Image.Resampling.LANCZOS)
        thumbnail = ImageOps.exif_transpose(image).convert("RGB")
        with io.BytesIO() as output:
            thumbnail.save(output, format="JPEG", quality=85)
            return output.getvalue()


def lambda_handler(event, context):
    processed = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = unquote_plus(record["s3"]["object"]["key"])
        if not key.startswith(UPLOAD_PREFIX) or key.endswith("/"):
            continue

        logger.info("Processing uploaded image")
        response = s3.get_object(Bucket=bucket, Key=key)
        with response["Body"] as body:
            if response["ContentLength"] > MAX_IMAGE_BYTES:
                raise ValueError("Image exceeds the 15 MiB limit")
            jpeg = create_thumbnail(body.read())

        relative_key = key[len(UPLOAD_PREFIX):]
        image_name = relative_key.rsplit("/", 1)[-1]
        suffix = PurePosixPath(image_name).suffix
        stem = relative_key.removesuffix(suffix)
        thumbnail_key = f"{THUMBNAIL_PREFIX}{stem}.jpg"

        s3.put_object(
            Bucket=bucket,
            Key=thumbnail_key,
            Body=jpeg,
            ContentType="image/jpeg",
        )
        logger.info("Thumbnail created")
        processed.append(thumbnail_key)

    return {"processed": processed}
