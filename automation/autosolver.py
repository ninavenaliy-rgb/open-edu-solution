import logging
import traceback

from cache import CacheContext
from errors import WrongAnswer, UnsupportedProblemType
from images.image_describer import ImageDescriber
from openedu.openedu import OpenEdu
from openedu.questions.freematch import FreeMatchQuestion
from openedu.questions.question import Question
from openedu.utils import parse_page_url, extract_quest_id
from automation.openedu_processor import OpenEduProcessor
from solvers.abstract_solver import AbstractSolver


class OpenEduAutoSolver(OpenEduProcessor):
    """OpenEduProcessor that solves problems"""
    require_incomplete = True

    def should_process(self, block_id: str):
        # Sequential IDs are plain hashes (no "block-v1:" prefix) — always re-enter
        # them so we can check each vertical inside individually.
        # Vertical/problem IDs are full block-v1:... IDs — skip only if we solved them.
        if not block_id.startswith('block-v1:'):
            return True
        return block_id not in self.app.storage.solved

    def process_problem(self, course_id: str, problem: list[Question]):
        answers = {}
        input_id = None
        all_answered = True
        for question in problem:
            if question.correct_answer is not None and question.correct_answer != "":
                continue  # this part already correct — skip only this part
            all_answered = False
            try:
                input_id, input_value = self.solver.solve(question)
                answers[input_id] = input_value
            except KeyError as e:
                print("Error:", e)
                traceback.print_exc()
                exit(1)
        if all_answered:
            print("problem already fully solved, skipping")
            return
        if input_id is None:
            return
        quest_id = extract_quest_id(input_id)
        new_block_id = f"block-v1:{course_id}+type@problem+block@{quest_id}"
        print(f"{answers=}")

        got, total = self.app.submit_answers(course_id, new_block_id, answers)
        logging.info(f"Solved ({got}/{total})")
        self.app.mark_block_as_completed(new_block_id)
        if got < total:
            raise WrongAnswer(quest_id, answers)

    def solve_by_url(self, url: str):
        course_id, seq, ver = parse_page_url(url)
        logging.debug(f"Course: {course_id}")
        logging.debug(f"Starting at block {seq}")

        wrong = []
        with self.cache_context:
            for vert in self.app.get_sequential_block(course_id, seq.block_id):
                print(vert)
                try:
                    self.process_vertical(vert.id, vert, course_id)
                except WrongAnswer as e:
                    print(f"[!] Неверный ответ на задачу {e.id}: {e.answer}")
                    wrong.append(e)
        if wrong:
            print(f"\nИтого неверных ответов: {len(wrong)}")
            for e in wrong:
                print(f"  - {e.id}: {e.answer}")
