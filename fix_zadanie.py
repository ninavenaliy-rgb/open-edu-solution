#!/usr/bin/env python3
"""Solve open choice questions in Задание blocks."""
from bs4 import BeautifulSoup
from openai import OpenAI
from log import setup_logging
from automation.autosolver import OpenEduAutoSolver
from solvers.openai_solver import GenericOpenAISolver
from tests.fakes import DummyDescriber
from openedu.questions.choice import singular_choice, plural_choice
from openedu.utils import extract_quest_id
import config

setup_logging()
course_id = 'urfu+HISTRUSCIV+spring_2026'
app = OpenEduAutoSolver(GenericOpenAISolver(), DummyDescriber())
openai = OpenAI(api_key=config.config['openai-key'], base_url=config.config['openai-base-url'])
SYSTEM_PROMPT = "Ты эксперт по истории России и российской цивилизации. Отвечай кратко и только на русском, без пояснений."

# Already solved: be0969f, 418442851f22, cbd504d, 0bff0789, 1907569b, 8fcc5161
SKIP_PROBS = {'be0969f63ff34ab0a8aef9088d0404e8', '418442851f224d1db54bfb97687bd553',
              'cbd504d46f8c4aba8256775fc5e6c579', '0bff0789283c4148a7052ebeb37c2839',
              '1907569b711642d8bb8b051015df60b0', '8fcc5161c82e4008a07bc0747b674a38'}

zadanie_blocks = [
    'block-v1:urfu+HISTRUSCIV+spring_2026+type@vertical+block@1f0ba42ce7f94e99b9d4d84cd6e0c35f',  # R3 Зад1
    'block-v1:urfu+HISTRUSCIV+spring_2026+type@vertical+block@82297878b6a34bce830f25c55220332c',  # R6 Зад1
    'block-v1:urfu+HISTRUSCIV+spring_2026+type@vertical+block@a61f795081004665a7ba3053df2c8d73',  # R7 Зад3
]

cache = app.app._api.api_storage.cache

def gpt(q_text, options, is_multiple=False):
    if is_multiple:
        prompt = f"Вопрос из курса по истории.\n{q_text}\n\nВыбери ВСЕ правильные варианты, каждый на новой строке:\n" + '\n'.join(options)
    else:
        prompt = f"Вопрос из курса по истории.\n{q_text}\n\nВыбери ОДИН правильный вариант:\n" + '\n'.join(options)
    r = openai.chat.completions.create(
        model='gpt-4o',
        messages=[{'role': 'system', 'content': SYSTEM_PROMPT}, {'role': 'user', 'content': prompt}]
    )
    ans = r.choices[0].message.content.strip()
    if is_multiple:
        return [l.strip() for l in ans.split('\n') if l.strip()]
    return ans

for blk_id in zadanie_blocks:
    blk_hash = blk_id.split('@')[-1][-12:]
    cache_key = f'https://courses.openedu.ru/xblock/{blk_id}'
    content = cache.get(cache_key)
    if not content:
        content = app.app._api.session.get(f'https://courses.openedu.ru/xblock/{blk_id}').text

    if not content or len(content) < 500:
        continue

    soup = BeautifulSoup(content, 'html.parser')
    print(f"\n=== {blk_hash} ===")

    for pw in soup.find_all('div', class_='problems-wrapper'):
        dc = pw.get('data-content', '')
        if not dc or len(dc) < 100:
            continue
        dc_soup = BeautifulSoup(dc, 'html.parser')

        first_inp = dc_soup.find('input', id=lambda x: x and x.startswith('input_'))
        if not first_inp:
            continue
        prob_hash = extract_quest_id(first_inp['id'])

        if prob_hash in SKIP_PROBS:
            print(f"  [{prob_hash[:12]}] SKIP (already solved)")
            continue

        # Check submit state
        submit_btn = dc_soup.find('button', class_='submit')
        if not submit_btn or submit_btn.get('disabled') is not None:
            print(f"  [{prob_hash[:12]}] LOCKED")
            continue

        # Get document text (paragraph before fieldsets)
        doc_text = ''
        for p in dc_soup.find_all('p'):
            t = p.get_text(strip=True)
            if t and len(t) > 20:
                doc_text += t + '\n'

        # Solve each fieldset (sub-question)
        answers = {}
        all_correct = True

        for i, fs in enumerate(dc_soup.find_all('fieldset')):
            legend = fs.find('legend')
            q = legend.get_text(strip=True) if legend else f'Question {i+1}'

            # Build full question with document context
            full_q = f"Документ:\n{doc_text[:500]}\n\nВопрос: {q}"

            # Radio options
            options = []
            ids = []
            vals = []
            for inp in fs.find_all('input', type='radio'):
                iid = inp.get('id', '')
                val = inp.get('value', '')
                label = fs.find('label', attrs={'for': iid})
                lbl = label.get_text(strip=True) if label else ''
                if lbl:
                    options.append(lbl)
                    ids.append(iid)
                    vals.append(val)

            checkbox_opts = []
            checkbox_ids = []
            checkbox_vals = []
            for inp in fs.find_all('input', type='checkbox'):
                iid = inp.get('id', '')
                val = inp.get('value', '')
                label = fs.find('label', attrs={'for': iid})
                lbl = label.get_text(strip=True) if label else ''
                if lbl:
                    checkbox_opts.append(lbl)
                    checkbox_ids.append(iid)
                    checkbox_vals.append(val)

            print(f"  [{prob_hash[:12]}] Sub {i+1}: {q[:60]}")

            if options:
                ans = gpt(full_q, options, False)
                print(f"    Options: {options}")
                print(f"    GPT: {ans}")
                # Find best match
                from solvers.utils import get_similar_index
                idx = get_similar_index(ans, options)
                if idx is None:
                    idx = 0
                    for j, opt in enumerate(options):
                        if ans.lower() in opt.lower() or opt.lower() in ans.lower():
                            idx = j
                            break
                # Build answer key from input id
                # key: input_HASH_N_1
                sub_id_parts = ids[idx].rsplit('_', 2)  # split off _choice_X
                sub_key = f'input_{prob_hash}_{i+2}_1'
                answers[sub_key] = vals[idx]
                print(f"    Answer: {sub_key} = {vals[idx]} ({options[idx]})")

            elif checkbox_opts:
                ans = gpt(full_q, checkbox_opts, True)
                print(f"    CheckOpts: {checkbox_opts}")
                print(f"    GPT: {ans}")
                from solvers.utils import get_similar_index
                chosen_vals = []
                if isinstance(ans, str):
                    ans = [ans]
                for a in ans:
                    idx = get_similar_index(a, checkbox_opts)
                    if idx is None:
                        idx = 0
                    chosen_vals.append(checkbox_vals[idx])
                sub_key = f'input_{prob_hash}_{i+2}_1[]'
                answers[sub_key] = chosen_vals

        if not answers:
            print(f"  [{prob_hash[:12]}] No answers built")
            continue

        print(f"  Submitting {len(answers)} answers...")
        prob_blk_id = f'block-v1:{course_id}+type@problem+block@{prob_hash}'
        got, total = app.app.submit_answers(course_id, prob_blk_id, answers)
        print(f"  Result: {got}/{total}")

# Check grade
r = app.app._api.session.get(f'https://courses.openedu.ru/api/course_home/progress/course-v1:{course_id}/')
data = r.json()
print(f"\nGrade: {data['course_grade']['percent']*100:.1f}%")
