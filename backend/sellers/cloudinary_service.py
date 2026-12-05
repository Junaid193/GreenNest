import logging
import cloudinary
import cloudinary.uploader
from django.conf import settings

logger = logging.getLogger(__name__)

MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'webp'}
ALLOWED_CONTENT_TYPES = {'image/jpeg', 'image/png', 'image/webp'}


class CloudinaryError(Exception):
    def __init__(self, detail: str, status_code: int = 400):
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code


def _ensure_cloudinary_configured() -> None:
    if not (
        settings.CLOUDINARY_CLOUD_NAME
        and settings.CLOUDINARY_API_KEY
        and settings.CLOUDINARY_API_SECRET
    ):
        raise CloudinaryError(
            'Cloudinary credentials are not configured on the server. '
            'Set CLOUDINARY_CLOUD_NAME, CLOUDINARY_API_KEY, and CLOUDINARY_API_SECRET in backend/.env.',
            status_code=503,
        )

    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
        secure=True,
    )


def _has_valid_magic_bytes(header: bytes) -> bool:
    if header.startswith(b'\xff\xd8\xff'):
        return True  # JPEG
    if header.startswith(b'\x89PNG\r\n\x1a\n'):
        return True  # PNG
    if len(header) >= 12 and header[:4] == b'RIFF' and header[8:12] == b'WEBP':
        return True  # WEBP
    return False


def validate_image_file(uploaded_file) -> None:
    filename = getattr(uploaded_file, 'name', '') or ''
    ext = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if ext not in ALLOWED_EXTENSIONS:
        raise CloudinaryError(
            f'Unsupported file extension for "{filename}". Allowed: JPG, JPEG, PNG, WEBP.',
            status_code=400,
        )

    content_type = (getattr(uploaded_file, 'content_type', '') or '').lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise CloudinaryError(
            f'Unsupported content type "{content_type}". Allowed: JPEG, PNG, WEBP.',
            status_code=400,
        )

    size = getattr(uploaded_file, 'size', 0) or 0
    if size <= 0:
        raise CloudinaryError(f'File "{filename}" is empty.', status_code=400)
    if size > MAX_IMAGE_SIZE_BYTES:
        raise CloudinaryError(
            f'File "{filename}" exceeds the 5 MB size limit.',
            status_code=400,
        )

    pos = uploaded_file.tell() if hasattr(uploaded_file, 'tell') else 0
    header = uploaded_file.read(16)
    if hasattr(uploaded_file, 'seek'):
        uploaded_file.seek(pos)

    if not _has_valid_magic_bytes(header):
        raise CloudinaryError(
            f'File "{filename}" is not a valid JPEG, PNG, or WEBP image.',
            status_code=400,
        )


def upload_image_to_folder(uploaded_file, folder: str) -> dict:
    validate_image_file(uploaded_file)
    _ensure_cloudinary_configured()

    try:
        result = cloudinary.uploader.upload(
            uploaded_file,
            folder=folder,
            resource_type='image',
            allowed_formats=list(ALLOWED_EXTENSIONS),
        )
    except Exception as exc:
        logger.error('Cloudinary upload failed (%s).', exc.__class__.__name__)
        raise CloudinaryError(
            'Image upload to Cloudinary failed. Please verify Cloudinary credentials or try again.',
            status_code=503,
        ) from exc

    return {
        'image_url': result['secure_url'],
        'public_id': result.get('public_id', ''),
        'width': result.get('width'),
        'height': result.get('height'),
        'format': result.get('format', ''),
        'bytes_size': result.get('bytes'),
    }


def upload_product_image(uploaded_file, product_id: int) -> dict:
    return upload_image_to_folder(uploaded_file, f'greennest/products/{product_id}')


def upload_store_logo(uploaded_file, seller_id: int) -> dict:
    return upload_image_to_folder(uploaded_file, f'greennest/stores/{seller_id}')


def delete_product_image(public_id: str) -> None:
    if not public_id:
        return
    try:
        _ensure_cloudinary_configured()
        cloudinary.uploader.destroy(public_id, resource_type='image')
    except Exception as exc:
        logger.warning('Failed to delete Cloudinary asset %s (%s).', public_id, exc.__class__.__name__)
