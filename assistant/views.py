from django.conf import settings
from django.core.cache import cache
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from erp_project.demo import DEMO_ACCOUNTS

from . import ai
from .models import ChatMessage, Conversation

LONGEST_QUESTION = 300
QUESTIONS_PER_HOUR = 30
HISTORY_LIMIT = 30

SUGGESTIONS = [
    'What should I buy this week?',
    'How were sales in the last 7 days?',
    'Which products sell best this month?',
    'Do customers pay more by UPI or cash?',
]


def is_demo(user):
    return settings.DEMO_LOGIN and user.username in [account['username'] for account in DEMO_ACCOUNTS]


def my_chats(request):
    """The saved chats of this user. Many visitors share a demo account, so there
    each visitor sees only the chats of their own browser."""
    chats = Conversation.objects.filter(user=request.user)
    if is_demo(request.user):
        chats = chats.filter(id__in=request.session.get('demo_chats', []))
    return chats


def _serialize_messages(conversation):
    if not conversation:
        return []
    return [
        {'role': m.role, 'text': m.text, 'tables': m.tables, 'ai': m.ai}
        for m in conversation.messages.all()
    ]


def chat(request, conversation_id=None):
    if conversation_id is not None:
        active = get_object_or_404(my_chats(request), id=conversation_id)
        request.session['conversation_id'] = active.id
    else:
        saved_id = request.session.get('conversation_id')
        active = my_chats(request).filter(id=saved_id).first() if saved_id else None

    history = my_chats(request)[:HISTORY_LIMIT]
    return render(request, 'assistant/chat.html', {
        'chat': _serialize_messages(active),
        'active_conversation': active,
        'history': history,
        'suggestions': SUGGESTIONS,
        'longest': LONGEST_QUESTION,
    })


def too_many_questions(user):
    """Count the questions of each user, so nobody can use up the free AI limit."""
    key = f'questions-{user.id}'
    cache.add(key, 0, timeout=3600)
    try:
        return cache.incr(key) > QUESTIONS_PER_HOUR
    except ValueError:  # the hour ended just now
        return False


@require_POST
def ask(request):
    question = request.POST.get('question', '').strip()
    if not question:
        return JsonResponse({'error': 'Type a question first.'}, status=400)
    if len(question) > LONGEST_QUESTION:
        return JsonResponse({'error': f'Use at most {LONGEST_QUESTION} letters.'}, status=400)
    if too_many_questions(request.user):
        return JsonResponse({'error': 'That is a lot of questions. Please try again in an hour.'}, status=429)

    conv_id = str(request.POST.get('conversation_id') or request.session.get('conversation_id') or '')
    conversation = my_chats(request).filter(id=conv_id).first() if conv_id.isdecimal() else None
    is_new = conversation is None
    if is_new:
        title = question[:60] + ('...' if len(question) > 60 else '')
        conversation = Conversation.objects.create(user=request.user, title=title)
        if is_demo(request.user):
            request.session['demo_chats'] = [*request.session.get('demo_chats', []), conversation.id]

    request.session['conversation_id'] = conversation.id

    recent = list(conversation.messages.order_by('-id')[:6])
    recent.reverse()
    history = [{'role': m.role, 'content': m.text} for m in recent]
    result = ai.ask(question, history)

    ChatMessage.objects.create(conversation=conversation, role=ChatMessage.Role.USER, text=question)
    ChatMessage.objects.create(
        conversation=conversation,
        role=ChatMessage.Role.ASSISTANT,
        text=result['answer'],
        tables=result['tables'],
        ai=result['ai'],
    )
    conversation.save(update_fields=['updated_at'])

    return JsonResponse({
        **result,
        'conversation_id': conversation.id,
        'conversation_title': conversation.title,
        'is_new': is_new,
    })


@require_POST
def clear(request):
    request.session.pop('conversation_id', None)
    return redirect('assistant')


@require_POST
def delete_conversation(request, conversation_id):
    conversation = get_object_or_404(my_chats(request), id=conversation_id)
    if request.session.get('conversation_id') == conversation.id:
        request.session.pop('conversation_id', None)
    conversation.delete()
    return redirect('assistant')
