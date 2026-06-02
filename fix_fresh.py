#!/usr/bin/env python3
"""Fix wrong test-question answers using fresh HTML (bypassing cache).

Strategy:
- Get blocks with wrong answers from progress API (only "Тестовое задание")
- For each block, fetch FRESH HTML via session.get() (no cache)
- Parse problems, find questions with correct_answer=None (= wrong/unanswered)
- Check if submit button is still enabled
- Use GPT-4o to answer
- Submit
"""
import json
from bs4 import BeautifulSoup
from openai import OpenAI
from log import setup_logging
from automation.autosolver import OpenEduAutoSolver
from solvers.openai_solver import GenericOpenAISolver
from tests.fakes import DummyDescriber
from openedu.questions.choice import ChoiceQuestion, singular_choice, plural_choice
from openedu.utils import extract_quest_id
import config

setup_logging()
course_id = 'urfu+HISTRUSCIV+spring_2026'
app = OpenEduAutoSolver(GenericOpenAISolver(), DummyDescriber())
openai = OpenAI(api_key=config.config['openai-key'], base_url=config.config['openai-base-url'])

SYSTEM_PROMPT = "Ты эксперт по истории России и российской цивилизации. Отвечай кратко и только на русском, без пояснений."


def gpt_text(question_text: str, options: list[str], is_multiple: bool):
    if is_multiple:
        prompt = (f"Вопрос из курса по истории российской цивилизации.\n{question_text}\n\n"
                  f"Выбери ВСЕ правильные варианты. Ответь только текстом вариантов, каждый на новой строке:\n"
                  + '\n'.join(options))
    else:
        prompt = (f"Вопрос из курса по истории российской цивилизации.\n{question_text}\n\n"
                  f"Выбери ОДИН правильный вариант. Ответь только текстом варианта:\n"
                  + '\n'.join(options))
    resp = openai.chat.completions.create(
        model='gpt-4o',
        messages=[{'role': 'system', 'content': SYSTEM_PROMPT}, {'role': 'user', 'content': prompt}]
    )
    answer = resp.choices[0].message.content.strip()
    if is_multiple:
        return [line.strip() for line in answer.split('\n') if line.strip()]
    return answer


# Get wrong blocks from progress API
r = app.app._api.session.get(f'https://courses.openedu.ru/api/course_home/progress/course-v1:{course_id}/')
data = r.json()
print(f"Current grade: {data['course_grade']['percent']*100:.1f}%")

wrong_blocks = []
for sec in data.get('section_scores', []):
    for ss in sec.get('subsections', []):
        dname = ss.get('display_name', '')
        if 'Тестовое задание' not in dname:
            continue
        p = ss.get('num_points_possible', 0)
        e = ss.get('num_points_earned', 0)
        prob_scores = ss.get('problem_scores', [])
        wrong = sum(1 for s in prob_scores if s.get('earned', 0) < s.get('possible', 1) and s.get('possible', 0) > 0)
        if wrong > 0:
            wrong_blocks.append(ss.get('block_key', ''))

print(f"Blocks with wrong test answers: {len(wrong_blocks)}")

total_fixed = 0
total_wrong = 0

for blk_id in wrong_blocks:
    print(f"\n=== {blk_id[-20:]} ===")

    # Fetch FRESH HTML (bypassing cache)
    html = app.app._api.session.get(f'https://courses.openedu.ru/xblock/{blk_id}').text
    soup = BeautifulSoup(html, 'html.parser')

    # Parse with fresh HTML — temporarily override cache
    cache_key = f'https://courses.openedu.ru/xblock/{blk_id}?show_correctness=always'
    original_cached = app.app._api.api_storage.cache.get(cache_key)
    app.app._api.api_storage.cache[cache_key] = html

    try:
        problems = app.app.parser.parse_vertical_block_html(html)
    except Exception as e:
        print(f"  Parse error: {e}")
        # Restore cache
        if original_cached is not None:
            app.app._api.api_storage.cache[cache_key] = original_cached
        elif cache_key in app.app._api.api_storage.cache:
            del app.app._api.api_storage.cache[cache_key]
        continue

    # Restore cache
    if original_cached is not None:
        app.app._api.api_storage.cache[cache_key] = original_cached
    elif cache_key in app.app._api.api_storage.cache:
        del app.app._api.api_storage.cache[cache_key]

    for problem in problems:
        # Get problem hash
        prob_hash = None
        for q in problem:
            if hasattr(q, 'id') and q.id and q.id.startswith('input_'):
                try:
                    prob_hash = extract_quest_id(q.id)
                    break
                except Exception:
                    pass
        if prob_hash is None:
            continue

        # Check if ANY question in this problem needs answering
        needs_answer = any(
            isinstance(q, ChoiceQuestion) and (q.correct_answer is None or q.correct_answer == "")
            for q in problem
        )
        if not needs_answer:
            continue

        # Check submit button state in fresh HTML
        prob_blk_id = f'block-v1:{course_id}+type@problem+block@{prob_hash}'
        prob_html = app.app._api.session.get(f'https://courses.openedu.ru/xblock/{prob_blk_id}').text
        prob_soup = BeautifulSoup(prob_html, 'html.parser')
        submit_btn = prob_soup.find('button', class_='submit')
        if submit_btn and submit_btn.get('disabled') is not None:
            print(f"  [{prob_hash[:12]}] LOCKED (max attempts), skipping")
            continue

        print(f"  [{prob_hash[:12]}] Solving {len(problem)} sub-question(s)...")

        answers = {}
        for question in problem:
            if not isinstance(question, ChoiceQuestion):
                continue
            if question.correct_answer is not None and question.correct_answer != "":
                continue  # already correct

            print(f"    Q: {question.text[:80]}")
            answer = gpt_text(question.text, question.options, question.is_multiple)
            print(f"    GPT: {answer}")

            try:
                if question.is_multiple:
                    if isinstance(answer, str):
                        answer = [answer]
                    iid, ival = plural_choice(answer, question.ids, question.options)
                else:
                    if isinstance(answer, list):
                        answer = answer[0]
                    iid, ival = singular_choice(answer, question.ids, question.options)
                answers[iid] = ival
            except Exception as e:
                print(f"    compose error: {e}")

        if not answers:
            continue

        print(f"  Submitting: {answers}")
        got, total = app.app.submit_answers(course_id, prob_blk_id, answers)
        print(f"  Result: {got}/{total}")
        if got == total and total > 0:
            total_fixed += 1
        else:
            total_wrong += 1

# Final grade
r2 = app.app._api.session.get(f'https://courses.openedu.ru/api/course_home/progress/course-v1:{course_id}/')
data2 = r2.json()
print(f"\n=== DONE ===")
print(f"Fixed: {total_fixed}, Still wrong: {total_wrong}")
print(f"Final grade: {data2['course_grade']['percent']*100:.1f}%")
