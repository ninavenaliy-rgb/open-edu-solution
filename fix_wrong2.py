#!/usr/bin/env python3
"""Submit known correct answers for remaining wrong questions."""
from log import setup_logging
from automation.autosolver import OpenEduAutoSolver
from solvers.openai_solver import GenericOpenAISolver
from tests.fakes import DummyDescriber

setup_logging()
course_id = 'urfu+HISTRUSCIV+spring_2026'
app = OpenEduAutoSolver(GenericOpenAISolver(), DummyDescriber())

def submit(qid, answers_dict):
    block_id = f'block-v1:{course_id}+type@problem+block@{qid}'
    got, total = app.app.submit_answers(course_id, block_id, answers_dict)
    print(f"  [{qid[:12]}] {got}/{total}")
    with app.cache_context:
        app.app.mark_block_as_completed(block_id)
    return got, total

print("=== Submitting corrected answers ===\n")

# eb86855593441d95d80d: "Город NE Руси, первая каменная крепость" → Москва (choice_3)
submit('eb86855593441d95d80d',
       {'input_eb86855593441d95d80d_2_1': 'choice_3'})

# bfcb26f5f8e43413af70: "Ляпинский городок основан в..." → 1364 г. (choice_0)
submit('bfcb26f5f8e43413af70',
       {'input_bfcb26f5f8e43413af70_2_1': 'choice_0'})

# 418442851f224d1db54bfb97687bd553: multi-part (Калка battle)
# sub_2_1: XIII в. (choice_2), sub_3_1: Калка (choice_1), sub_4_1: Чингисхан (choice_0)
submit('418442851f224d1db54bfb97687bd553', {
    'input_418442851f224d1db54bfb97687bd553_2_1': 'choice_2',  # XIII в.
    'input_418442851f224d1db54bfb97687bd553_3_1': 'choice_1',  # Калка
    'input_418442851f224d1db54bfb97687bd553_4_1': 'choice_0',  # Чингисхан
})

# 1d284a36a13124a60714: "Отмена кормлений связана с..." → земской реформой (choice_1)
submit('1d284a36a13124a60714',
       {'input_1d284a36a13124a60714_2_1': 'choice_1'})

# b6192d8ca9ef9f1fb630: "В XVII в. хронологически раньше..." → Азовское сидение 1637 (choice_2)
submit('b6192d8ca9ef9f1fb630',
       {'input_b6192d8ca9ef9f1fb630_2_1': 'choice_2'})

# 182a26364e8509015775: XVII в. произведения: Смол.кремль+Покрова в Филях+парсуны Ушакова
# choice_0=Смоленский кремль, choice_1=Покрова в Филях, choice_5=парсуны Симона Ушакова
submit('182a26364e8509015775',
       {'input_182a26364e8509015775_2_1[]': ['choice_0', 'choice_1', 'choice_5']})

# 0bff0789283c4148a7052ebeb37c2839: multi-part, Смута document
# sub_2_1: О каком событии → Земской собор (choice_0)
# sub_3_1: В каком году → 1613 (choice_2)
# sub_4_1: Как называется период → Смута (choice_1) — already correct
submit('0bff0789283c4148a7052ebeb37c2839', {
    'input_0bff0789283c4148a7052ebeb37c2839_2_1': 'choice_0',  # Земской собор
    'input_0bff0789283c4148a7052ebeb37c2839_3_1': 'choice_2',  # 1613
    'input_0bff0789283c4148a7052ebeb37c2839_4_1': 'choice_1',  # Смута
})

# 5500e1c565a872bcb0cc: "Евдокия Лопухина была..." → последней русской царицей (choice_1)
submit('5500e1c565a872bcb0cc',
       {'input_5500e1c565a872bcb0cc_2_1': 'choice_1'})

# 6d86a247426898019995: "Дворцовый переворот – это..." → попытка переворота заговорщиками (choice_0)
submit('6d86a247426898019995',
       {'input_6d86a247426898019995_2_1': 'choice_0'})

# 2e71702c6a46b441dca5: "По велению Екатерины II основан..." → Севастополь (choice_2)
submit('2e71702c6a46b441dca5',
       {'input_2e71702c6a46b441dca5_2_1': 'choice_2'})

# 836c950b6415ec361cf4: "Россия отказалась от импорта шведского железа в..." → 1709 (choice_0)
submit('836c950b6415ec361cf4',
       {'input_836c950b6415ec361cf4_2_1': 'choice_0'})

# 581344989062be0405e1: "Уткинская пристань располагалась в..." → село Слобода (choice_2)
submit('581344989062be0405e1',
       {'input_581344989062be0405e1_2_1': 'choice_2'})

# 86a1bca051b2dd344ddc: "Крупномасштабные боевые действия ГВ начались..." → 17 мая 1918 (choice_2)
submit('86a1bca051b2dd344ddc',
       {'input_86a1bca051b2dd344ddc_2_1': 'choice_2'})

# f491a7f254e6c9c69c65: "Наступление 1917 закончилось..." → провалом, 60 тыс. жертв (choice_0)
submit('f491a7f254e6c9c69c65',
       {'input_f491a7f254e6c9c69c65_2_1': 'choice_0'})

# 14b516966d9f9d4ac612: нерешенные проблемы к 1917: аграрный + трудовое законодательство + война
submit('14b516966d9f9d4ac612',
       {'input_14b516966d9f9d4ac612_2_1[]': ['choice_0', 'choice_1', 'choice_4']})

# 2eabab0f71b59379e4bd: "Кол-во крестьянских выступлений WWI" → более 700 (choice_2)
submit('2eabab0f71b59379e4bd',
       {'input_2eabab0f71b59379e4bd_2_1': 'choice_2'})

# f83e5527cdb0f42620de: "учебных пунктов на Урале в 1941" → 2 500 (choice_2)
submit('f83e5527cdb0f42620de',
       {'input_f83e5527cdb0f42620de_2_1': 'choice_2'})

# 6502531e6fef5dc65d00: "обучали лыжные батальоны" → представители коренных народов (choice_1)
submit('6502531e6fef5dc65d00',
       {'input_6502531e6fef5dc65d00_2_1': 'choice_1'})

# 391f7bab3e606d39a201: "Ивдель–Приобье завершено в..." → 1967 г. (choice_0)
submit('391f7bab3e606d39a201',
       {'input_391f7bab3e606d39a201_2_1': 'choice_0'})

# 0d11adb14b31bd2689cc: "После ликвидации совнархозов роль местных органов..." → не изменилась (choice_1)
submit('0d11adb14b31bd2689cc',
       {'input_0d11adb14b31bd2689cc_2_1': 'choice_1'})

# a6ab78ff0e0d7c24207b: "Доктрина развитого социализма на 1 этапе перестройки..." → не изменяется (choice_3)
submit('a6ab78ff0e0d7c24207b',
       {'input_a6ab78ff0e0d7c24207b_2_1': 'choice_3'})

print("\nDone.")
