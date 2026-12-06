"""

isoler_ressource— Fonction Lambda du rôle role-backend-app
--------------------------------------------------------------------
Objectif pédagogique (PFA) :
Cette fonction illustre le principe d'isolation des ressources par IAM :
même si le code ci-dessous contenait une erreur ou tentait d'accéder à
un autre bucket S3, l'appel serait rejeté par AWS car le rôle d'exécution
(`role-backend-app`) n'autorise que le bucket défini dans la variable
d'environnement BUCKET_NAME (voir BackendAppScopedPolicy, section 7.1
du rapport d'audit).

Déclencheur recommandé : S3 (ObjectCreated) sur le préfixe "uploads/"
Runtime : Python 3.12
Dépendance externe : Pillow (à ajouter via une Lambda Layer, voir README)
"""

import os
import io
import logging

import boto3
from PIL import Image

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client("s3")

# Le bucket est injecté par variable d'environnement plutôt que codé en dur,
# pour rester cohérent avec la policy scoped (un seul bucket autorisé).
BUCKET_NAME = os.environ.get("BUCKET_NAME", "pfa-backend-bucket")
THUMBNAIL_PREFIX = "thumbnails/"
SOURCE_PREFIX = "uploads/"
THUMBNAIL_SIZE = (200, 200)


def lambda_handler(event, context):
    """
    Point d'entrée Lambda. Traite chaque objet S3 reçu dans l'événement,
    génère une miniature, et l'écrit dans le même bucket (préfixe thumbnails/).
    """
    results = []

    for record in event.get("Records", []):
        try:
            source_bucket = record["s3"]["bucket"]["name"]
            source_key = record["s3"]["object"]["key"]

            # --- Démonstration du principe d'isolation ---
            # On vérifie explicitement que l'événement concerne bien le bucket
            # autorisé par le rôle IAM. Si ce n'est pas le cas, on refuse de
            # traiter l'objet plutôt que de tenter un appel qui échouerait de
            # toute façon côté IAM (AccessDenied).
            if source_bucket != BUCKET_NAME:
                logger.warning(
                    "Bucket source '%s' hors périmètre autorisé ('%s') — objet ignoré.",
                    source_bucket,
                    BUCKET_NAME,
                )
                results.append({"key": source_key, "status": "ignored_out_of_scope"})
                continue

            if not source_key.startswith(SOURCE_PREFIX):
                logger.info("Objet '%s' hors préfixe surveillé, ignoré.", source_key)
                continue

            thumbnail_key = resize_and_store(source_bucket, source_key)
            results.append({"key": source_key, "thumbnail": thumbnail_key, "status": "ok"})

        except Exception as exc:  # noqa: BLE001 — on log puis on continue le lot
            logger.error("Échec du traitement de l'objet %s : %s", record, exc)
            results.append({"record": record, "status": "error", "error": str(exc)})

    return {"processed": len(results), "results": results}


def resize_and_store(bucket: str, source_key: str) -> str:
    """
    Télécharge l'image source depuis S3, la redimensionne, et enregistre
    la miniature dans le même bucket sous le préfixe thumbnails/.
    """
    logger.info("Téléchargement de s3://%s/%s", bucket, source_key)
    response = s3_client.get_object(Bucket=bucket, Key=source_key)
    image_bytes = response["Body"].read()

    with Image.open(io.BytesIO(image_bytes)) as image:
        image = image.convert("RGB")
        image.thumbnail(THUMBNAIL_SIZE)

        buffer = io.BytesIO()
        image.save(buffer, format="JPEG", quality=85)
        buffer.seek(0)

    filename = os.path.basename(source_key)
    thumbnail_key = f"{THUMBNAIL_PREFIX}{filename}"

    logger.info("Écriture de la miniature vers s3://%s/%s", bucket, thumbnail_key)
    s3_client.put_object(
        Bucket=bucket,
        Key=thumbnail_key,
        Body=buffer,
        ContentType="image/jpeg",
    )

    return thumbnail_key