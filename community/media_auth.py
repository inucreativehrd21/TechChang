"""Nginx auth_request gate for user-uploaded files with per-record visibility."""

from pathlib import PurePosixPath
from urllib.parse import unquote, urlsplit

from django.http import HttpResponse
from django.views.decorators.http import require_safe

from common.audit import record
from common.models import AccessRecord

from .models import (
    Answer, CollectionProject, Comment, Portfolio, PortfolioAsset,
    PortfolioCollection, Project, Question, QuestionImage,
)


IMAGE_EXTENSIONS = {'.jpg', '.jpeg', '.png', '.gif', '.webp', '.avif', '.bmp', '.tif', '.tiff', '.ico'}
DOCUMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx', '.txt', '.zip', '.hwp'}


def _question_visible(question, user):
    if question.is_deleted:
        return False
    if question.category.name == '문의':
        return user.is_authenticated and (user.is_staff or user.pk == question.author_id)
    return not question.is_locked or user.is_authenticated


def _question_uploads(name):
    if name.startswith(('question_files/', 'questions/')):
        field = 'file' if name.startswith('question_files/') else 'image'
        for question in Question.objects.filter(**{field: name}).select_related('category'):
            yield question, question, question.author_id
        if field == 'image':
            for upload in QuestionImage.objects.filter(image=name).select_related('question__category'):
                yield upload, upload.question, upload.question.author_id
    elif name.startswith('answers/'):
        for answer in Answer.objects.filter(image=name, is_deleted=False).select_related('question__category'):
            yield answer, answer.question, answer.author_id
    elif name.startswith('comments/'):
        comments = Comment.objects.filter(image=name).select_related('question__category', 'answer__question__category')
        for comment in comments:
            if comment.answer_id and comment.answer.is_deleted:
                continue
            if comment.question_id or comment.answer_id:
                yield comment, comment.question or comment.answer.question, comment.author_id


def _record_private_view(request, upload, owner_id):
    if request.user.is_staff and request.user.pk != owner_id:
        record(request, AccessRecord.Action.PRIVATE_MEDIA_VIEW, target=owner_id,
               resource=upload._meta.model_name, object_id=upload.pk)


def _question_media_visible(name, request):
    for upload, question, owner_id in _question_uploads(name):
        if _question_visible(question, request.user):
            if question.category.name == '문의':
                _record_private_view(request, upload, owner_id)
            return True
    return False


def _portfolio_uploads(name):
    if name.startswith('portfolio/html_assets/'):
        assets = PortfolioAsset.objects.filter(image=name).select_related('collection')
        for asset in assets:
            yield asset, asset.collection
        return
    elif name.startswith('portfolio/profiles/'):
        fields = ((Portfolio, 'profile_image'), (PortfolioCollection, 'profile_image'))
    elif name.startswith('portfolio/hero_backgrounds/'):
        fields = ((Portfolio, 'hero_background_image'), (PortfolioCollection, 'hero_background_image'))
    elif name.startswith('portfolio/projects/'):
        fields = ((Project, 'image'), (CollectionProject, 'image'))
    else:
        return
    for model, field in fields:
        records = model.objects.filter(**{field: name})
        if model in (Project, CollectionProject):
            parent = 'portfolio' if model is Project else 'portfolio_collection'
            for upload in records.select_related(parent):
                yield upload, getattr(upload, parent)
        else:
            for portfolio in records:
                yield portfolio, portfolio


def _portfolio_media_visible(name, request):
    user = request.user
    for upload, portfolio in _portfolio_uploads(name):
        if portfolio.is_publicly_visible():
            return True
        if user.is_authenticated and (user.is_staff or user.pk == portfolio.user_id):
            _record_private_view(request, upload, portfolio.user_id)
            return True
    return False


@require_safe
def media_authorization(request):
    """Return 204 only for an authorized, known upload; Nginx serves the bytes."""
    original_uri = request.headers.get('X-Original-URI', '')
    path = unquote(urlsplit(original_uri).path)
    if not path.startswith('/media/') or '\\' in path or '\x00' in path:
        return HttpResponse(status=403)
    name = path[len('/media/'):]
    if not name or any(part in ('', '.', '..') for part in name.split('/')):
        return HttpResponse(status=403)
    extension = PurePosixPath(name).suffix.lower()
    if name.startswith('question_files/'):
        allowed = extension in DOCUMENT_EXTENSIONS and _question_media_visible(name, request)
    elif name.startswith(('questions/', 'answers/', 'comments/')):
        allowed = extension in IMAGE_EXTENSIONS and _question_media_visible(name, request)
    elif name.startswith('portfolio/'):
        allowed = extension in IMAGE_EXTENSIONS and _portfolio_media_visible(name, request)
    else:
        allowed = False
    return HttpResponse(status=204 if allowed else 403)
