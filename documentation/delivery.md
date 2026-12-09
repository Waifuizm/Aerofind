# AeroFind cloud delivery

The table records the evidence to collect in the team AWS account. Record the test date, observed result and image filename in the pull request or report.

| Report section | Evidence to collect |
| --- | --- |
| System Architecture | Architecture diagram and end-to-end demo |
| VPC Implementation | Cloud-02 VPC with DNS settings |
| Subnets and Route Tables | Cloud-03 subnets and AZs, Cloud-04 attached IGW, Cloud-05 public routes, Cloud-06 private routes, Cloud-07 subnet associations |
| Security Groups and IAM | Cloud-08 through Cloud-10 inbound rules, Cloud-14 backend IAM policy, Cloud-15 EC2 role, Cloud-16 Lambda role |
| S3 Integration | Cloud-11 bucket, Cloud-12 bucket permissions, Cloud-13 prefixes after upload |
| Lambda Implementation | Cloud-17 through Cloud-20 function, code, configuration and S3 trigger, Cloud-21 original, Cloud-22 generated thumbnail |
| CloudWatch Monitoring | Cloud-23 successful log stream, Errors metric and seven-day log retention |
| Cost Management | Cloud-01 budget settings, billing review and cleanup result |

Suggested branch: `feature/aws-infrastructure`. Include the three infrastructure templates, Lambda source and requirements, architecture and verified evidence. Review the staged files for credentials, private keys, personal information and build artifacts before committing. Prepare the demo video with the team.
