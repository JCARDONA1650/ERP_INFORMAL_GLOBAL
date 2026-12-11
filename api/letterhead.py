"""El membrete desde la API.

Es la cara de la empresa: solo el Administrador la cambia, y cada cambio queda
en la bitácora. Los demás no la configuran, pero sus descargas salen con ella.
"""
from django.core.exceptions import ValidationError as DjangoValidationError
from PIL import Image, UnidentifiedImageError
from rest_framework import serializers, status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from django.http import HttpResponse

from accounts.services import audit
from reports.exports import to_pdf
from reports.models import MAX_BYTES, MAX_LADO, Letterhead
from reports.sample import sample_payroll_table

from .permissions import IsAdministrador, company_of

# Lo que se puede subir. No por la extensión, que se cambia en un segundo:
# la imagen se abre de verdad antes de guardarla.
FORMATOS = {"PNG", "JPEG", "WEBP"}
CAMPOS_DE_IMAGEN = {"logo", "signature_image"}


class LetterheadSerializer(serializers.ModelSerializer):
    # Las imágenes no viajan en el JSON: se suben aparte, como el soporte de
    # una compra. Aquí solo se dice si las hay y dónde mirarlas.
    has_logo = serializers.SerializerMethodField()
    has_signature = serializers.SerializerMethodField()
    company_name = serializers.CharField(source="company.name", read_only=True)
    header_preview = serializers.SerializerMethodField()

    class Meta:
        model = Letterhead
        fields = [
            "signature_name", "signature_title", "show_signature_in_payroll",
            "accent_color", "header_lines", "footer_text",
            "has_logo", "has_signature", "company_name", "header_preview",
            "updated_at",
        ]
        read_only_fields = [
            "has_logo", "has_signature", "company_name", "header_preview", "updated_at",
        ]

    def get_has_logo(self, plantilla) -> bool:
        return bool(plantilla.logo)

    def get_has_signature(self, plantilla) -> bool:
        return bool(plantilla.signature_image)

    def get_header_preview(self, plantilla) -> list[str]:
        """Lo que va a salir bajo el nombre, ya resuelto con los datos de la empresa."""
        return plantilla.lineas()


def _validar_imagen(archivo) -> None:
    """Que sea una imagen de verdad, y que quepa en una cabecera.

    La extensión no prueba nada. Y un logo de ocho megas en cada página hace un
    PDF que no se puede mandar por correo.
    """
    if archivo.size > MAX_BYTES:
        raise serializers.ValidationError(
            {"file": f"La imagen pesa demasiado: el máximo son {MAX_BYTES // (1024 * 1024)} MB."}
        )
    try:
        with Image.open(archivo) as imagen:
            imagen.verify()
            formato, (ancho, alto) = imagen.format, imagen.size
    except (UnidentifiedImageError, OSError) as exc:
        raise serializers.ValidationError(
            {"file": "Eso no es una imagen que se pueda leer. Sube un PNG o un JPG."}
        ) from exc
    finally:
        archivo.seek(0)

    if formato not in FORMATOS:
        raise serializers.ValidationError(
            {"file": f"Formato no admitido ({formato}). Sube un PNG o un JPG."}
        )
    if max(ancho, alto) > MAX_LADO:
        raise serializers.ValidationError(
            {"file": f"La imagen es enorme ({ancho}×{alto}). El máximo son {MAX_LADO} px de lado."}
        )


class LetterheadView(APIView):
    """La plantilla de la empresa: leerla, cambiarla y cargar sus imágenes."""

    permission_classes = [IsAdministrador]
    # Los datos van en JSON y las imágenes en multipart: la misma dirección
    # atiende las dos cosas y DRF elige por el tipo de contenido.
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    def _plantilla(self) -> Letterhead:
        """La de la empresa, creándola vacía la primera vez.

        Así la pantalla no tiene que distinguir entre «no existe» y «está sin
        llenar»: siempre hay una, y sin datos los documentos salen como antes.
        """
        empresa = company_of(self.request)
        plantilla = Letterhead.all_objects.filter(company=empresa).first()
        if plantilla is None:
            plantilla = Letterhead(company=empresa)
            plantilla.save()
        return plantilla

    def get(self, request):
        return Response(LetterheadSerializer(self._plantilla()).data)

    def patch(self, request):
        plantilla = self._plantilla()
        serializer = LetterheadSerializer(plantilla, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            serializer.save(updated_by=request.user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                exc.message_dict if hasattr(exc, "error_dict") else exc.messages
            ) from exc
        audit(request.user, "guardar", "Letterhead", plantilla.pk, "membrete")
        return Response(LetterheadSerializer(plantilla).data)

    def post(self, request):
        """Sube el logo o la firma. `field` dice cuál."""
        campo = request.data.get("field")
        if campo not in CAMPOS_DE_IMAGEN:
            raise serializers.ValidationError(
                {"field": "Di qué imagen se sube: «logo» o «signature_image»."}
            )
        archivo = request.FILES.get("file")
        if archivo is None:
            raise serializers.ValidationError({"file": "No llegó ningún archivo."})
        _validar_imagen(archivo)

        plantilla = self._plantilla()
        setattr(plantilla, campo, archivo)
        plantilla.updated_by = request.user
        try:
            plantilla.save()
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                exc.message_dict if hasattr(exc, "error_dict") else exc.messages
            ) from exc
        audit(request.user, "adjuntar", "Letterhead", plantilla.pk, f"{campo}: {archivo.name[:80]}")
        return Response(LetterheadSerializer(plantilla).data)

    def delete(self, request):
        """Quita el logo o la firma. La plantilla se queda."""
        campo = request.query_params.get("field")
        if campo not in CAMPOS_DE_IMAGEN:
            raise serializers.ValidationError(
                {"field": "Di qué imagen se quita: «logo» o «signature_image»."}
            )
        plantilla = self._plantilla()
        imagen = getattr(plantilla, campo)
        if imagen:
            imagen.delete(save=False)
        setattr(plantilla, campo, None)
        plantilla.updated_by = request.user
        plantilla.save()
        audit(request.user, "borrar", "Letterhead", plantilla.pk, f"{campo}")
        return Response(LetterheadSerializer(plantilla).data, status=status.HTTP_200_OK)


class LetterheadPreviewView(APIView):
    """El PDF de muestra: el documento de verdad con datos inventados.

    Se genera el PDF y no una maqueta en HTML porque una maqueta se vería
    distinta del documento, y acabaríamos arreglando la vista previa en vez
    del archivo que de verdad se entrega.

    Los datos son inventados a propósito: para mirar cómo queda un logo no
    hace falta enseñar los sueldos de nadie.
    """

    permission_classes = [IsAdministrador]

    def get(self, request):
        pdf = to_pdf(sample_payroll_table())
        respuesta = HttpResponse(pdf, content_type="application/pdf")
        # `inline`: se mira dentro de la pantalla. Quien quiera el archivo lo
        # descarga desde el visor.
        respuesta["Content-Disposition"] = 'inline; filename="membrete_muestra.pdf"'
        return respuesta
