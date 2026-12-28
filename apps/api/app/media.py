"""Private original images and metadata-free display derivatives."""
from io import BytesIO
import warnings

from azure.core.exceptions import AzureError, ResourceNotFoundError
from azure.storage.blob import BlobServiceClient, ContentSettings
from PIL import Image, ImageOps, UnidentifiedImageError

MAX_IMAGE_BYTES = 10 * 1024 * 1024
MAX_PDF_BYTES = 15 * 1024 * 1024
Image.MAX_IMAGE_PIXELS = 50_000_000  # phones take 24-48 MP stills
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}


class MediaUnavailable(Exception):
    pass


class AzureImageStore:
    def __init__(self, connection_string, container):
        if not connection_string:
            raise MediaUnavailable("Private image storage is not configured.")
        try:
            self.service = BlobServiceClient.from_connection_string(connection_string)
            self.container = self.service.get_container_client(container)
            if self.container.get_container_properties().get("public_access"):
                raise MediaUnavailable("Image storage must be private.")
        except (AzureError, ValueError) as exc:
            raise MediaUnavailable("Private image storage is unavailable.") from exc

    def put(self, key, content, mime):
        try:
            self.container.upload_blob(key, content, overwrite=False, content_settings=ContentSettings(content_type=mime, cache_control="no-store"))
        except AzureError as exc:
            raise MediaUnavailable("The image could not be saved. Please try again.") from exc

    def get(self, key):
        try:
            return self.container.download_blob(key).readall()
        except AzureError as exc:
            raise MediaUnavailable("The image is unavailable. Please try again.") from exc

    def delete(self, key):
        try:
            self.container.delete_blob(key)
        except ResourceNotFoundError:
            return
        except AzureError as exc:
            raise MediaUnavailable("Image cleanup needs a retry.") from exc


def prepare_image(raw, declared_mime):
    if not raw or len(raw) > MAX_IMAGE_BYTES:
        raise ValueError("Choose a JPEG, PNG or WebP image up to 10 MB.")
    if declared_mime not in FORMATS.values():
        raise ValueError("Choose a JPEG, PNG or WebP image. Other file types are not supported.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(BytesIO(raw)) as check:
                if FORMATS.get(check.format) != declared_mime:
                    raise ValueError("This file's contents do not match its image type.")
                if getattr(check, "n_frames", 1) != 1:
                    raise ValueError("Choose a still photograph rather than an animated image.")
                check.verify()
            with Image.open(BytesIO(raw)) as source:
                oriented = ImageOps.exif_transpose(source)
                oriented.thumbnail((1600, 1600))
                # Fresh pixels avoid copying EXIF, GPS, text chunks or other metadata.
                preview = Image.new("RGB", oriented.size, "white")
                if oriented.mode in ("RGBA", "LA") or "transparency" in oriented.info:
                    rgba = oriented.convert("RGBA")
                    preview.paste(rgba, mask=rgba.getchannel("A"))
                else:
                    preview.paste(oriented.convert("RGB"))
                output = BytesIO()
                preview.save(output, "JPEG", quality=88)
                return output.getvalue()
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError, Image.DecompressionBombWarning) as exc:
        raise ValueError("This image could not be opened safely. Try a different photograph.") from exc


class CaptureBodyLimit:
    """Bound multipart bodies before FastAPI spools an uploaded file."""
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        evidence = path.endswith("/evidence")
        audio = path == "/api/v1/interview/contribution"
        if scope["type"] != "http" or scope.get("method") != "POST" or not (path.endswith("/capture") or evidence or audio):
            return await self.app(scope, receive, send)
        from starlette.responses import JSONResponse
        limit = (25 * 1024 * 1024 if audio else MAX_PDF_BYTES if evidence else MAX_IMAGE_BYTES) + 64 * 1024
        headers = dict(scope.get("headers", []))
        length = headers.get(b"content-length", b"0")
        try:
            too_large = int(length) > limit
        except ValueError:
            too_large = True
        data = bytearray()
        if not too_large:
            while True:
                message = await receive()
                if message["type"] == "http.disconnect":
                    return
                part = message.get("body", b"")
                if len(data) + len(part) > limit:
                    too_large = True
                    break
                data.extend(part)
                if not message.get("more_body", False):
                    break
        if too_large:
            response = JSONResponse({"code": "file_too_large" if evidence else "image_too_large", "message": "Keep your recording under 25 MB." if audio else "Choose an image up to 10 MB or a PDF up to 15 MB." if evidence else "Choose an image up to 10 MB.", "retryable": False}, status_code=413, headers={"Cache-Control": "no-store"})
            return await response(scope, receive, send)
        sent = False
        async def replay():
            nonlocal sent
            if not sent:
                sent = True
                return {"type": "http.request", "body": bytes(data), "more_body": False}
            return await receive()
        await self.app(scope, replay, send)


def validate_pdf(raw):
    """Permit bounded, parseable, static PDFs; never execute or extract content."""
    from pypdf import PdfReader
    from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
    if not raw or len(raw) > MAX_PDF_BYTES:
        raise ValueError("Choose a PDF up to 15 MB.")
    if not raw.startswith(b"%PDF-") or b"%%EOF" not in raw[-1024:]:
        raise ValueError("Choose a valid PDF document, not a renamed file.")
    try:
        reader = PdfReader(BytesIO(raw), strict=True)
        if reader.is_encrypted:
            raise ValueError("Password-protected PDFs are not supported. Choose an unencrypted copy.")
        if not 0 < len(reader.pages) <= 200:
            raise ValueError("Choose a PDF with 1 to 200 pages.")
        forbidden = {"/JS", "/JavaScript", "/AA", "/OpenAction", "/A", "/Launch", "/EmbeddedFiles", "/EmbeddedFile", "/RichMedia", "/XFA", "/AcroForm", "/URI", "/GoToR", "/SubmitForm", "/ImportData", "/Rendition", "/Movie", "/Sound", "/3D", "/Collection"}
        stack = [reader.trailer]
        seen = set()
        steps = 0
        while stack:
            steps += 1
            if steps > 10000:
                raise ValueError("This PDF is too complex. Choose a simpler document or photograph.")
            value = stack.pop()
            if isinstance(value, IndirectObject):
                key = (value.idnum, value.generation)
                if key in seen:
                    continue
                seen.add(key)
                value = value.get_object()
            if isinstance(value, DictionaryObject):
                key = ("object", id(value))
                if key in seen:
                    continue
                seen.add(key)
                if forbidden.intersection(value.keys()) or value.get("/Type") == "/Filespec":
                    raise ValueError("Choose a static PDF without scripts, actions, forms or embedded files.")
                stack.extend(value.values())
            elif isinstance(value, ArrayObject):
                key = ("array", id(value))
                if key not in seen:
                    seen.add(key)
                    stack.extend(value)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError("This PDF could not be read. Choose a valid static PDF or a photograph.") from exc
