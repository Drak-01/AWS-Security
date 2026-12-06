# DevOps 

###  Rôle DevOps / CI-CD — `role-devops-cicd`

| Élément | Détail |
|---|---|
| Nom du rôle | `role-devops-cicd` |
| Équipe | DevOps |
| Objectif | Permettre au pipeline CI/CD de déployer les fonctions Lambda et de gérer les déploiements Amplify, sans accès IAM ni accès complet à S3 |
| Entité de confiance | Fournisseur OIDC CI/CD (ex: GitHub Actions) ou service AWS `codepipeline.amazonaws.com` selon l'outil utilisé |
| Policies attachées | Policy personnalisée `DevOpsCicdScopedPolicy` (voir ci-dessous) |
| MFA requis | Sans objet (rôle assumé via OIDC/CI, pas d'identifiant long terme) |

**Policy JSON proposée (`DevOpsCicdScopedPolicy`) :**

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "DeploiementLambda",
      "Effect": "Allow",
      "Action": [
        "lambda:UpdateFunctionCode",
        "lambda:UpdateFunctionConfiguration",
        "lambda:PublishVersion",
        "lambda:GetFunction"
      ],
      "Resource": "arn:aws:lambda:eu-west-1:*:function:*"
    },
    {
      "Sid": "GestionAmplify",
      "Effect": "Allow",
      "Action": [
        "amplify:StartDeployment",
        "amplify:GetApp",
        "amplify:ListApps"
      ],
      "Resource": "*"
    },
    {
      "Sid": "RefusExpliciteIAM",
      "Effect": "Deny",
      "Action": "iam:*",
      "Resource": "*"
    }
  ]
}
```