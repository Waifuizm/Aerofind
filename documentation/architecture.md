# AeroFind system architecture

```mermaid
flowchart LR
    Browser -->|HTTP or HTTPS| Frontend
    subgraph Frankfurt["AWS eu-central-1"]
        subgraph VPC["AeroFind VPC 10.0.0.0/16"]
            subgraph Public["Public subnet 10.0.1.0/24"]
                Frontend["Frontend EC2 · Nginx"]
                Backend["Backend EC2 · Flask/Gunicorn"]
                Frontend -->|Private IP · TCP 8000| Backend
            end
            subgraph Private["Private subnets 10.0.2.0/24 and 10.0.3.0/24 · distinct AZs"]
                Database["RDS MySQL"]
            end
            Backend -->|TCP 3306| Database
        end
        Backend -->|IAM instance profile| Original["Private S3 · uploads/"]
        Original -->|ObjectCreated| Lambda["Image processor Lambda"]
        Lambda -->|JPEG within 400 × 400| Thumbnail["Same S3 bucket · thumbnails/"]
        Lambda -->|Logs · 7 days| Logs["CloudWatch Logs"]
    end
```

The public route table reaches the internet through the internet gateway. The private subnet route table contains the VPC local route. TCP 8000 accepts traffic from the frontend security group and TCP 3306 accepts traffic from the backend security group. SSH is limited to the respective developer IPv4 address. The backend generates time-limited URLs for the original images. Lambda runs outside the VPC.
