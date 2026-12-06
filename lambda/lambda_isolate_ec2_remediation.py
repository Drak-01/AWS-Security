import boto3
import os
import json
import logging
from botocore.exceptions import ClientError


# ============================================================
# Configuration
# ============================================================

logger = logging.getLogger()
logger.setLevel(logging.INFO)

ec2_client = boto3.client("ec2")
lightsail_client = boto3.client("lightsail")


# Security Group utilisé pour isoler les instances EC2
QUARANTINE_SECURITY_GROUP_ID = os.environ.get(
    "QUARANTINE_SECURITY_GROUP_ID"
)

# Permet de tester la Lambda sans modifier l'infrastructure
DRY_RUN = os.environ.get("DRY_RUN", "false").lower() == "true"


# ============================================================
# Utilitaires
# ============================================================

def get_finding_information(event):
    """
    Extrait les informations principales d'un finding GuardDuty.
    """

    detail = event.get("detail", {})

    finding_id = detail.get("id", "Unknown")

    finding_type = detail.get(
        "type",
        "Unknown"
    )

    severity = detail.get(
        "severity",
        "Unknown"
    )

    resource = detail.get(
        "resource",
        {}
    )

    return {
        "finding_id": finding_id,
        "finding_type": finding_type,
        "severity": severity,
        "resource": resource,
    }


def get_resource_type(resource):
    """
    Détermine le type de ressource concernée par le finding.
    """

    if not resource:
        return "UNKNOWN"

    # EC2
    if resource.get("instanceDetails"):
        return "EC2"

    # S3
    if resource.get("s3BucketDetails"):
        return "S3"

    # EKS
    if resource.get("eksClusterDetails"):
        return "EKS"

    # IAM
    if resource.get("accessKeyDetails"):
        return "IAM"

    return "UNKNOWN"


# ============================================================
# EC2
# ============================================================

def isolate_ec2(resource):
    """
    Isole une instance EC2 en remplaçant ses Security Groups
    par le Security Group de quarantaine.
    """

    instance_details = resource.get(
        "instanceDetails",
        {}
    )

    instance_id = instance_details.get(
        "instanceId"
    )

    if not instance_id:
        raise ValueError(
            "Impossible de trouver l'Instance ID EC2."
        )

    if not QUARANTINE_SECURITY_GROUP_ID:
        raise ValueError(
            "QUARANTINE_SECURITY_GROUP_ID n'est pas définie."
        )

    logger.info(
        "EC2 détectée : %s",
        instance_id
    )

    logger.info(
        "Security Group de quarantaine : %s",
        QUARANTINE_SECURITY_GROUP_ID
    )

    if DRY_RUN:
        logger.warning(
            "[DRY_RUN] EC2 %s aurait été isolée.",
            instance_id
        )

        return {
            "status": "DRY_RUN",
            "resource_type": "EC2",
            "instance_id": instance_id,
            "quarantine_security_group":
                QUARANTINE_SECURITY_GROUP_ID
        }

    try:

        ec2_client.modify_instance_attribute(
            InstanceId=instance_id,
            Groups=[
                QUARANTINE_SECURITY_GROUP_ID
            ]
        )

        logger.info(
            "EC2 %s isolée avec succès.",
            instance_id
        )

        return {
            "status": "SUCCESS",
            "resource_type": "EC2",
            "instance_id": instance_id,
            "quarantine_security_group":
                QUARANTINE_SECURITY_GROUP_ID
        }

    except ClientError as error:

        logger.error(
            "Erreur lors de l'isolation EC2 %s : %s",
            instance_id,
            error
        )

        raise


# ============================================================
# LIGHTSAIL
# ============================================================

def handle_lightsail(resource):
    """
    Traitement spécifique pour Lightsail.

    Attention :
    GuardDuty ne fournit pas nécessairement un
    Lightsail instanceId dans le finding comme il le fait
    pour EC2.

    Cette fonction est donc volontairement séparée afin
    d'éviter d'appliquer une opération EC2 à Lightsail.
    """

    logger.warning(
        "Ressource Lightsail détectée."
    )

    logger.warning(
        "Une stratégie d'isolation Lightsail spécifique "
        "doit être appliquée."
    )

    if DRY_RUN:

        logger.warning(
            "[DRY_RUN] Aucune modification Lightsail effectuée."
        )

        return {
            "status": "DRY_RUN",
            "resource_type": "LIGHTSAIL"
        }

    return {
        "status": "NOT_IMPLEMENTED",
        "resource_type": "LIGHTSAIL",
        "message": (
            "Aucune isolation automatique Lightsail "
            "n'a été exécutée."
        )
    }


# ============================================================
# S3
# ============================================================

def handle_s3(resource):
    """
    Point d'extension pour les findings S3.

    Pour l'instant, aucune modification automatique
    n'est effectuée.
    """

    logger.warning(
        "Finding S3 détecté."
    )

    if DRY_RUN:

        return {
            "status": "DRY_RUN",
            "resource_type": "S3"
        }

    return {
        "status": "NOT_IMPLEMENTED",
        "resource_type": "S3",
        "message": (
            "Remédiation S3 non configurée."
        )
    }


# ============================================================
# IAM
# ============================================================

def handle_iam(resource):
    """
    Point d'extension pour les findings IAM.
    """

    access_key_details = resource.get(
        "accessKeyDetails",
        {}
    )

    principal_id = access_key_details.get(
        "principalId"
    )

    user_name = access_key_details.get(
        "userName"
    )

    logger.warning(
        "Finding IAM détecté - User: %s - Principal: %s",
        user_name,
        principal_id
    )

    return {
        "status": "NOT_IMPLEMENTED",
        "resource_type": "IAM",
        "user_name": user_name,
        "principal_id": principal_id
    }


# ============================================================
# EKS
# ============================================================

def handle_eks(resource):
    """
    Point d'extension pour les findings EKS.
    """

    eks_details = resource.get(
        "eksClusterDetails",
        {}
    )

    cluster_name = eks_details.get(
        "name"
    )

    logger.warning(
        "Finding EKS détecté - Cluster: %s",
        cluster_name
    )

    return {
        "status": "NOT_IMPLEMENTED",
        "resource_type": "EKS",
        "cluster_name": cluster_name
    }


# ============================================================
# Lambda principale
# ============================================================

def lambda_handler(event, context):

    logger.info(
        "========== GuardDuty Remediation =========="
    )

    logger.info(
        "Event reçu : %s",
        json.dumps(event)
    )

    try:

        finding = get_finding_information(event)

        finding_id = finding["finding_id"]
        finding_type = finding["finding_type"]
        severity = finding["severity"]
        resource = finding["resource"]

        logger.info(
            "Finding ID : %s",
            finding_id
        )

        logger.info(
            "Finding Type : %s",
            finding_type
        )

        logger.info(
            "Severity : %s",
            severity
        )

        # Détermination de la ressource
        resource_type = get_resource_type(
            resource
        )

        logger.info(
            "Type de ressource détecté : %s",
            resource_type
        )

        # ====================================================
        # Routage vers la remédiation appropriée
        # ====================================================

        if resource_type == "EC2":

            result = isolate_ec2(
                resource
            )

        elif resource_type == "LIGHTSAIL":

            result = handle_lightsail(
                resource
            )

        elif resource_type == "S3":

            result = handle_s3(
                resource
            )

        elif resource_type == "IAM":

            result = handle_iam(
                resource
            )

        elif resource_type == "EKS":

            result = handle_eks(
                resource
            )

        else:

            logger.warning(
                "Type de ressource inconnu."
            )

            result = {
                "status": "IGNORED",
                "resource_type": "UNKNOWN"
            }

        # ====================================================
        # Réponse
        # ====================================================

        response = {
            "finding_id": finding_id,
            "finding_type": finding_type,
            "severity": severity,
            "resource_type": resource_type,
            "remediation": result
        }

        logger.info(
            "Résultat de la remédiation : %s",
            json.dumps(response)
        )

        return response

    except Exception as error:

        logger.exception(
            "Erreur pendant la remédiation GuardDuty."
        )

        raise error