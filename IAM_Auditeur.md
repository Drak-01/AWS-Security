# role-backup-automation

```josn
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AccesS3SourceDestination",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:ListBucket",
        "s3:DeleteObject"
      ],
      "Resource": [
        "arn:aws:s3:::pfa-backend-bucket",
        "arn:aws:s3:::pfa-backend-bucket/*",
        "arn:aws:s3:::pfa-backend-backup",
        "arn:aws:s3:::pfa-backend-backup/*"
      ]
    },
    {
      "Sid": "GlueEtAthenaLecture",
      "Effect": "Allow",
      "Action": [
        "glue:GetDatabase",
        "glue:GetDatabases",
        "glue:GetTable",
        "glue:GetTables",
        "glue:GetPartition",
        "glue:GetPartitions",
        "athena:StartQueryExecution",
        "athena:GetQueryExecution",
        "athena:GetQueryResults",
        "athena:GetWorkGroup"
      ],
      "Resource": "*"
    }
  ]
}
```