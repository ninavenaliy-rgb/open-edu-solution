#!/usr/bin/env python3
"""Fix wrong answers: ask GPT-4o (with vision for image questions) and re-submit."""
import json, re, base64, requests as req_lib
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

WRONG_IDS = [
    'be0969f63ff34ab0a8aef9088d0404e8',
    'eb86855593441d95d80d', 'bfcb26f5f8e43413af70',
    '418442851f224d1db54bfb97687bd553',
    '1d284a36a13124a60714', 'b6192d8ca9ef9f1fb630',
    '182a26364e8509015775',
    'cbd504d46f8c4aba8256775fc5e6c579',
    '0bff0789283c4148a7052ebeb37c2839',
    '5500e1c565a872bcb0cc', '6d86a247426898019995',
    '2e71702c6a46b441dca5', '836c950b6415ec361cf4',
    '581344989062be0405e1',
    '1907569b711642d8bb8b051015df60b0',
    '43b1668c5d4bb42b6c90', '86a1bca051b2dd344ddc',
    'f491a7f254e6c9c69c65', '14b516966d9f9d4ac612',
    '2eabab0f71b59379e4bd', 'f83e5527cdb0f42620de',
    '6502531e6fef5dc65d00', '098950fee6bb6673d49b',
    '391f7bab3e606d39a201', '8c0486f959d0a9c9cf2e',
    '0d11adb14b31bd2689cc', 'a6ab78ff0e0d7c24207b',
]

SYSTEM_PROMPT = "Ты эксперт по истории России и российской цивилизации. Отвечай кратко и только на русском, без пояснений."


def gpt_text(question_text: str, options: list[str], is_multiple: bool) -> list[str] | str:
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


def fetch_image_b64(url: str) -> str:
    full_url = 'https:' + url if url.startswith('//') else url
    r = req_lib.get(full_url, timeout=15)
    return base64.b64encode(r.content).decode()


def gpt_vision_match(question_text: str, options: list[str], image_urls: list[str]) -> list[str]:
    """Return list of answers (one per image, in order)."""
    opts_str = '\n'.join(f"{i+1}. {o}" for i, o in enumerate(options))
    content = [{'type': 'text', 'text': (
        f"Вопрос из курса по истории российской цивилизации.\n{question_text}\n\n"
        f"Варианты ответов:\n{opts_str}\n\n"
        f"На изображениях {len(image_urls)} картин/памятников. "
        f"Для каждого изображения по порядку выбери ОДИН правильный вариант из списка выше. "
        f"Каждый вариант используй ровно один раз. "
        f"Ответ: только строки вида '1: текст варианта', '2: текст варианта', и т.д."
    )}]
    for url in image_urls:
        b64 = fetch_image_b64(url)
        content.append({'type': 'image_url', 'image_url': {'url': f'data:image/jpeg;base64,{b64}'}})

    resp = openai.chat.completions.create(
        model='gpt-4o',
        messages=[{'role': 'user', 'content': content}]
    )
    answer = resp.choices[0].message.content.strip()
    print(f"  Vision response:\n{answer}")

    answers = {}
    for line in answer.split('\n'):
        m = re.match(r'(\d+)[.:\-]\s*(.+)', line.strip())
        if m:
            answers[int(m.group(1))] = m.group(2).strip()
    return [answers.get(i+1, options[0]) for i in range(len(image_urls))]


with open('userdata/blocks.json') as f:
    raw_blocks = json.load(f)

processed = set()

for bid in raw_blocks:
    if 'HISTRUSCIV' not in bid or 'type@vertical' not in bid:
        continue
    try:
        html = app.app._api.session.get(f'https://courses.openedu.ru/xblock/{bid}').text
    except Exception as e:
        continue

    if not any(wid in html for wid in WRONG_IDS if wid not in processed):
        continue

    try:
        problems = app.app.parser.parse_vertical_block_html(html)
    except Exception:
        continue

    soup = BeautifulSoup(html, 'html.parser')

    for problem in problems:
        # Get problem hash
        problem_hash = None
        for q in problem:
            if hasattr(q, 'id') and q.id and q.id.startswith('input_'):
                try:
                    problem_hash = extract_quest_id(q.id)
                    break
                except Exception:
                    pass
        if problem_hash is None or problem_hash not in WRONG_IDS or problem_hash in processed:
            continue

        print(f"\n[{problem_hash}] {len(problem)} sub-question(s)")

        # Find data-content with this problem
        problem_dc_soup = None
        for ddd in soup.find_all('div', class_='problems-wrapper'):
            dc = str(ddd.get('data-content', ''))
            if problem_hash in dc:
                problem_dc_soup = BeautifulSoup(dc, 'html.parser')
                break

        # Check if this problem has image-paired tables
        tables_with_img = []
        if problem_dc_soup:
            content_div = problem_dc_soup.find('div', class_='problem')
            if content_div:
                for table in content_div.find_all('table', recursive=True):
                    imgs = table.find_all('img')
                    fs = table.find_all('fieldset')
                    if imgs and fs:
                        tables_with_img.append((imgs[0], fs[0]))

        has_images = len(tables_with_img) > 0

        if has_images:
            print(f"  Image question: {len(tables_with_img)} image+fieldset pairs")
            # Get question text
            q_text = ''
            if problem_dc_soup:
                for p in problem_dc_soup.find_all('p'):
                    t = p.get_text(strip=True)
                    if t and len(t) > 20:
                        q_text = t
                        break
            # Get options from first fieldset
            options = []
            ids = []
            if tables_with_img:
                fs = tables_with_img[0][1]
                for inp in fs.find_all('input', type='radio'):
                    iid = inp.get('id', '')
                    label = fs.find('label', attrs={'for': iid})
                    text = label.get_text(strip=True) if label else ''
                    if text:
                        options.append(text)
                        ids.append(iid)

            print(f"  Options: {options}")
            image_urls = [t[0].get('src', '') for t in tables_with_img]

            vision_answers = gpt_vision_match(q_text, options, image_urls)
            print(f"  Assigned answers: {vision_answers}")

            # Build answers dict: each fieldset → its answer
            answers = {}
            for i, (img_tag, fs) in enumerate(tables_with_img):
                answer_text = vision_answers[i] if i < len(vision_answers) else options[0]
                # Get all inputs in this fieldset
                fs_inputs = [(inp.get('id', ''), inp.get('value', '')) for inp in fs.find_all('input', type='radio')]
                fs_labels = {}
                for inp in fs.find_all('input', type='radio'):
                    iid = inp.get('id', '')
                    label = fs.find('label', attrs={'for': iid})
                    if label:
                        fs_labels[label.get_text(strip=True)] = inp.get('value', '')

                # Find best matching option
                from solvers.utils import get_similar_index
                fs_opts = list(fs_labels.keys())
                fs_vals = list(fs_labels.values())
                try:
                    idx = get_similar_index(answer_text, fs_opts)
                    if idx is None:
                        # Exact or partial match
                        idx = 0
                        for j, opt in enumerate(fs_opts):
                            if answer_text.lower() in opt.lower() or opt.lower() in answer_text.lower():
                                idx = j
                                break
                    chosen_val = fs_vals[idx]
                except Exception:
                    chosen_val = fs_vals[0] if fs_vals else 'choice_0'

                # Get the quest_id for this fieldset
                first_inp = fs.find('input', type='radio')
                if first_inp:
                    try:
                        from solvers.utils import extract_choice_from_id
                        quest_key, _ = extract_choice_from_id(first_inp.get('id', ''))
                        answers[quest_key] = chosen_val
                    except Exception as e:
                        print(f"  ID parse error: {e}")

        else:
            # Text-only questions
            answers = {}
            for question in problem:
                if not isinstance(question, ChoiceQuestion):
                    print(f"  SKIP non-choice: {type(question).__name__}")
                    continue
                if question.correct_answer is not None and question.correct_answer != "":
                    continue
                print(f"  Q: {question.text[:80]}")
                answer = gpt_text(question.text, question.options, question.is_multiple)
                print(f"  GPT: {answer}")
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
                    print(f"  compose error: {e}")

        if not answers:
            print(f"  No answers, skipping")
            continue

        block_id = f'block-v1:{course_id}+type@problem+block@{problem_hash}'
        print(f"  Submitting {len(answers)} answer(s)...")
        got, total = app.app.submit_answers(course_id, block_id, answers)
        print(f"  Result: {got}/{total}")
        with app.cache_context:
            app.app.mark_block_as_completed(block_id)
        processed.add(problem_hash)

    if len(processed) == len(WRONG_IDS):
        break

print(f"\nОбработано: {len(processed)}/{len(WRONG_IDS)}")
remaining = [wid for wid in WRONG_IDS if wid not in processed]
if remaining:
    print("Не найдено:", remaining)
