
from django.contrib import messages
from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST
from django.utils import timezone

from django.core.exceptions import ValidationError

from ..forms import QuestionForm
from ..models import Question, QuestionImage
from ..validators import validate_image_file
from ..utils import award_points, deduct_points
from .base_views import readable_questions
from common.models import PointHistory

# 게시글당 최대 이미지 개수 (레거시 image 포함)
MAX_POST_IMAGES = 10


def _save_question_images(request, question):
    """업로드된 다중 이미지(name='images')를 검증 후 QuestionImage로 저장."""
    files = request.FILES.getlist('images')
    if not files:
        return 0

    # 기존 이미지 수(레거시 단일 + 갤러리)를 고려해 총량 제한
    existing = (1 if question.image else 0) + question.images.count()
    saved = 0

    for f in files:
        if existing + saved >= MAX_POST_IMAGES:
            messages.warning(
                request,
                f'이미지는 최대 {MAX_POST_IMAGES}개까지 첨부할 수 있어 일부는 추가되지 않았습니다.'
            )
            break
        try:
            validate_image_file(f)
        except ValidationError as e:
            messages.warning(request, f'{f.name}: {" ".join(e.messages)}')
            continue
        QuestionImage.objects.create(question=question, image=f)
        saved += 1

    return saved

@login_required(login_url='common:login')
def question_create(request):
    if request.method == 'POST':
        form = QuestionForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                question = form.save(commit=False)
                question.author = request.user  # author 속성에 로그인 계정 저장
                question.create_date = timezone.now()
                question.save()

                # 다중 이미지 첨부 저장
                _save_question_images(request, question)

                # 질문 작성 포인트 지급 (50포인트) - 유틸리티 함수 사용
                award_points(
                    user=request.user,
                    amount=50,
                    description=f'질문 작성: {question.subject[:30]}',
                    reason=PointHistory.REASON_ADMIN
                )

                messages.success(request, '게시글이 성공적으로 등록되었습니다. (+50 포인트)')
                return redirect('community:index')
            except Exception:
                # 예외 문구(DB·경로 정보)는 화면에 보여 주지 않고 서버 로그에만 남겨요
                import logging
                logging.getLogger(__name__).exception('게시글 저장 실패: user=%s', request.user.pk)
                messages.error(request, '게시글 저장 중 오류가 발생했습니다. 잠시 뒤 다시 시도해 주세요.')
        else:
            messages.error(request, '폼 유효성 검사에 실패했습니다. 입력 내용을 확인해주세요.')
    else:
        form = QuestionForm()
    context = {'form': form}
    return render(request, 'community/question_form.html', context)

@login_required(login_url='common:login')
def question_modify(request, question_id):
    question = get_object_or_404(Question, pk=question_id)
    # 작성자 본인 + 관리자는 연구팀 칼럼도 고칠 수 있다(작성자는 연구팀 그대로 유지)
    if not question.can_edit(request.user):
        messages.error(request, '수정권한이 없습니다')
        return redirect('community:detail', question_id=question.id)
    if request.method == "POST":
        form = QuestionForm(request.POST, request.FILES, instance=question)
        if form.is_valid():
            question = form.save(commit=False)
            question.modify_date = timezone.now()  # 수정일시 저장
            question.save()

            # 다중 이미지 추가 첨부 저장
            _save_question_images(request, question)

            return redirect('community:detail', question_id=question.id)
    else:
        form = QuestionForm(instance=question)
    context = {'form': form, 'question': question}
    return render(request, 'community/question_form.html', context)

@login_required(login_url='common:login')
def question_delete(request, question_id):
    """질문 안전 삭제 (Soft Delete)"""
    question = get_object_or_404(Question, pk=question_id, is_deleted=False)
    
    # 권한 검증
    if request.user != question.author:
        messages.error(request, '삭제권한이 없습니다')
        return redirect('community:detail', question_id=question.id)
    
    if request.method == 'POST':
        # Soft delete 실행
        question.is_deleted = True
        question.deleted_date = timezone.now()
        question.save()

        # 포인트 차감 (작성 시 지급된 50포인트 회수) - 유틸리티 함수 사용
        deduct_points(
            user=request.user,
            amount=50,
            description=f'질문 삭제: {question.subject[:30]}',
            reason=PointHistory.REASON_ADMIN
        )

        messages.success(request, '질문이 삭제되었습니다. (-50 포인트)')
        return redirect('community:index')
    
    # GET 요청시 확인 페이지 표시
    context = {'question': question}
    return render(request, 'community/question_delete_confirm.html', context)

@login_required(login_url='common:login')
def question_operator_pick(request, question_id):
    """운영자 픽 지정/해제 — 관리자(superuser)만, POST 로만."""
    if request.method != 'POST' or not request.user.is_superuser:
        messages.error(request, '운영자 픽은 관리자만 지정할 수 있습니다')
        return redirect('community:detail', question_id=question_id)
    question = get_object_or_404(Question, pk=question_id, is_deleted=False)
    question.operator_pick = not question.operator_pick
    question.operator_pick_at = timezone.now() if question.operator_pick else None
    question.save(update_fields=['operator_pick', 'operator_pick_at'])
    messages.success(request, '운영자 픽으로 지정했습니다' if question.operator_pick else '운영자 픽을 해제했습니다')
    return redirect('community:detail', question_id=question.id)


@login_required(login_url='common:login')
@require_POST
def question_vote(request, question_id):
    question = get_object_or_404(readable_questions(request.user), pk=question_id)
    if request.user == question.author:
        messages.error(request, '본인이 작성한 글은 추천할 수 없습니다')
    elif question.voter.filter(id=request.user.id).exists():
        messages.warning(request, '이미 추천한 글입니다')
    else:
        question.voter.add(request.user)
        messages.success(request, '글을 추천했습니다')
    return redirect('community:detail', question_id=question.id)
