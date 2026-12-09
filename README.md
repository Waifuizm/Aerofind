# AeroFind — Airport Lost and Found Management System

AeroFind is a cloud-based web application designed to help airport staff register, search, track and manage lost and found items. The project was developed for the **Cloud Based Services** course and demonstrates the integration of AWS infrastructure, a Python REST API, a relational database and a browser-based frontend.

## Features

- Staff authentication and session-based access control
- Dashboard with total, lost, found and returned item statistics
- Lost and found item registration, search and filtering
- Dynamic categories retrieved from the database
- Item details, location, registration date and reporter contact information
- Image upload to private Amazon S3 storage
- Automatic thumbnail generation using AWS Lambda and Pillow
- Temporary presigned URLs for image access
- Item status updates, deletion and logout

## Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | HTML, CSS, JavaScript, Bootstrap |
| Backend | Python, Flask, SQLAlchemy, Gunicorn |
| Database | Amazon RDS for MySQL |
| Web server | Nginx |
| Compute | Amazon EC2, Ubuntu |
| Storage | Amazon S3 |
| Serverless processing | AWS Lambda, Pillow |
| Networking and access | Amazon VPC, security groups, AWS IAM |
| Version control | Git and GitHub |

## AWS Architecture

The demonstration environment was deployed in **Europe (Stockholm), `eu-north-1`**.

```mermaid
flowchart TD
    U[Staff browser] --> F[Frontend EC2 - Nginx]
    F -->|/api reverse proxy| B[Backend EC2 - Flask / Gunicorn]
    B -->|SQL over TLS| R[(Amazon RDS - MySQL)]
    B -->|Upload original images| S[(Private Amazon S3)]
    S -->|Object created - uploads/| L[AWS Lambda - Image processor]
    L -->|Write thumbnails/| S
    B -->|Generate temporary signed URLs| U
    U -->|Retrieve signed images| S
```

The EC2 instances and database communicate through the VPC. Nginx serves the static frontend and forwards `/api/` requests to the backend using its private network address. S3 and Lambda are regional managed services, not resources hosted inside the VPC itself.

### AWS Services

| Service | Purpose |
| --- | --- |
| Amazon VPC | Network isolation and controlled communication between application components |
| Amazon EC2 | Two instances for frontend and backend deployment |
| Amazon RDS | Persistent storage of users, categories and item records |
| Amazon S3 | Private storage of original images and thumbnails |
| AWS Lambda | Event-driven image resizing and thumbnail generation |

## Image Processing Workflow

1. An authenticated staff member registers an item.
2. The backend accepts its JPEG or PNG image and uploads a JPEG to `uploads/` in S3.
3. The S3 object-created event triggers Lambda.
4. Lambda uses Pillow to generate a thumbnail that fits within 400 × 400 pixels and saves it under `thumbnails/`.
5. The backend generates time-limited presigned URLs for image retrieval.
6. The dashboard and item list display thumbnails; the details page displays the original uploaded image.

## Database Design

The MySQL schema contains three primary tables:

| Table | Purpose |
| --- | --- |
| `users` | Staff identity, email, password hash and role |
| `categories` | Item category identifiers and names |
| `items` | Item information, status, reporter details, image key, registration date and creator |

```mermaid
erDiagram
    USERS ||--o{ ITEMS : creates
    CATEGORIES ||--o{ ITEMS : classifies
    USERS {
        int id PK
        varchar full_name
        varchar email
        varchar password_hash
        varchar role
    }
    CATEGORIES {
        int id PK
        varchar name
    }
    ITEMS {
        int id PK
        varchar item_name
        text description
        int category_id FK
        varchar location
        enum status
        varchar reporter_name
        varchar reporter_email
        varchar image_key
        timestamp reported_date
        int created_by FK
        timestamp updated_at
    }
```

Supported item statuses: `Lost`, `Found`, `Returned`.

## REST API

| Method | Endpoint | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Application health check |
| POST | `/api/login` | Authenticate staff |
| POST | `/api/logout` | End the current session |
| GET | `/api/categories` | Retrieve categories |
| GET | `/api/statistics` | Retrieve dashboard statistics |
| GET | `/api/items` | List and filter items |
| POST | `/api/items` | Register an item |
| GET | `/api/items/{id}` | Retrieve item details |
| PUT | `/api/items/{id}` | Update an item |
| PATCH | `/api/items/{id}/status` | Change item status |
| DELETE | `/api/items/{id}` | Delete an item record |
| POST | `/api/upload` | Upload an image using multipart form data |

## Repository Structure

```text
AeroFind/
├── backend/                 # Flask API and backend configuration
│   └── app.py
├── frontend/                # Static web application
│   └── js/
│       ├── api.js
│       ├── app.js
│       └── config.js
├── database/
│   └── schema.sql           # MySQL database schema
├── lambda/
│   └── lambda_function.py   # S3 image processing handler
└── README.md
```

## Deployment Guide

### 1. Prepare the repository and backend

```bash
git clone https://github.com/Waifuizm/Aerofind.git
cd Aerofind/backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Use the backend's configuration or environment template, if present, to supply the required database connection settings, Flask secret key, AWS region and S3 bucket name. Configure MySQL TLS with the appropriate Amazon RDS CA bundle. Do not commit actual credentials or private keys.

### 2. Configure Amazon RDS

- Create a MySQL database instance and restrict database access to the backend security group.
- Initialize `aerofind_db` and apply `database/schema.sql` to a new database.
- Create a restricted application database user and a staff account with a securely hashed password.

### 3. Configure S3 and Lambda

- Create a private S3 bucket with public access blocked.
- Assign an EC2 IAM role with read/write access to the required `uploads/` objects and read access to `thumbnails/`.
- Deploy the Lambda handler with its Pillow dependency built for the selected Lambda runtime and architecture.
- Grant Lambda read access to `uploads/` and write access to `thumbnails/`, together with logging permissions.
- Configure an object-created trigger limited to the `uploads/` prefix to avoid recursive thumbnail processing.
- Ensure the backend uses the correct regional S3 endpoint and Signature Version 4.

### 4. Deploy the application

- Run the Flask backend with Gunicorn under the `aerofind` systemd service on port 8000.
- Deploy the frontend files to `/var/www/aerofind` on the frontend EC2 instance.
- Configure Nginx to serve the frontend and reverse proxy `/api/` to the backend's private IP address and port 8000.
- Set the frontend API base to `/api` and disable mock mode in `frontend/js/config.js`.
- Restrict backend and database access through security groups. Use HTTPS for a public production deployment; the classroom demonstration used SSH tunneling for browser access.

### 5. Verify the deployment

Open the frontend and sign in with a configured staff account. Register a test item, upload an image, verify its thumbnail, update its status and test logout. The `/api/health` endpoint can also be used to check backend availability.

## Security

- Password hashes instead of plaintext passwords in the database.
- Session-based authentication and CSRF tokens for protected state-changing requests.
- IAM roles for AWS service access without embedding static AWS access keys in frontend code.
- Private S3 objects accessed using presigned URLs with a 300-second expiry.
- Private network communication between frontend and backend.
- TLS for the RDS connection.
- Secrets and SSH private keys must remain outside the public repository.

These measures are part of the demonstration architecture, not a claim of a completed production security audit.

## Functional Verification

The following manual checks were reported as successful during deployment:

| Test | Result |
| --- | --- |
| Staff login | Passed |
| Dashboard statistics | Passed |
| Item registration and listing | Passed |
| Dynamic category retrieval | Passed |
| Original image upload and display | Passed |
| Lambda thumbnail generation and display | Passed |
| Details category and registration date display | Passed |
| Mark item as returned | Passed |
| Delete test item | Passed |
| Logout and denial of protected item access | Passed |

These are manual integration tests, not an automated test suite or performance benchmark.

## Project Limitations and Future Improvements

- The displayed registration date is generated by the database. A separately selected incident date is not currently persisted by the API.
- Thumbnail generation is asynchronous, so a newly uploaded thumbnail may not be immediately available.
- Production HTTPS, broader automated testing, monitoring, backup and recovery procedures can be developed further.
- A comprehensive secret-history and production security audit remains outside the verified demonstration scope.

## Team Responsibilities

| Role | Main responsibilities |
| --- | --- |
| Cloud Engineer | AWS networking, EC2, RDS, S3, Lambda, IAM and deployment |
| Backend Developer | Flask API, database integration, authentication and image handling |
| Frontend Developer | User interface, dashboard, forms and REST API integration |

## Cost Management

This project was built as an academic AWS demonstration. Monitor billing and remove or stop unused resources after capturing the required screenshots and demo video. Stopping EC2 instances does not eliminate all charges: storage, database resources and other retained infrastructure may still incur costs.

## Conclusion

AeroFind demonstrates how a traditional web application can use managed cloud services and event-driven processing to provide persistent data storage, secure image retrieval and automated thumbnail generation in an integrated AWS environment.
