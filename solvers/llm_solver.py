import json
import logging
import os.path
import threading
from abc import abstractmethod, ABC
from concurrent.futures import ThreadPoolExecutor, as_completed

from openedu.questions.fill import FillQuestion
from openedu.questions.freematch import FreeMatchQuestion
from openedu.questions.choice import ChoiceQuestion
from openedu.questions.fixed_match import FixedMatchQuestion
from openedu.questions.new_match import NewMatchQuestion
from openedu.questions.select import SelectQuestion
from solvers.abstract_solver import AbstractSolver


class LLMSolver(AbstractSolver, ABC):
    cache_fn: str
    _lock: threading.Lock

    @property
    def cache_path(self):
        return os.path.join("userdata", self.cache_fn)

    __cache: dict

    def __init__(self):
        self.__cache = self.load_cache()
        self._lock = threading.Lock()

    def cache_get(self, key: str):
        return self.__cache[key]

    def cache_set(self, key: str, val):
        self.__cache[key] = val
        self.save_cache(self.__cache)

    @abstractmethod
    def make_gpt_request(self, query) -> str:
        pass

    def get_answer(self, query) -> str:
        with self._lock:
            if query in self.__cache:
                logging.debug("Picking LLM answer from cache")
                return self.cache_get(query)
        logging.debug("Question was not in cache")
        raw_result = self.make_gpt_request(query).strip()
        result = '\n'.join([line.strip() for line in raw_result.split('\n')])
        with self._lock:
            self.cache_set(query, result)
        return result

    def prefetch(self, questions: list) -> None:
        """Fetch LLM answers for all questions in parallel, warming the cache."""
        queries = []
        for question in questions:
            if question.correct_answer is not None and question.correct_answer != "":
                continue
            try:
                queries.append(question.query())
            except Exception:
                pass

        uncached = [q for q in queries if q not in self.__cache]
        if not uncached:
            return

        logging.debug(f"Prefetching {len(uncached)} questions in parallel")
        with ThreadPoolExecutor(max_workers=10) as pool:
            futures = {pool.submit(self.get_answer, q): q for q in uncached}
            for future in as_completed(futures):
                try:
                    future.result()
                except Exception as e:
                    logging.warning(f"Prefetch error: {e}")

    def load_cache(self):
        try:
            with open(self.cache_path, encoding='utf-8') as f:
                cache = json.load(f)
        except FileNotFoundError:
            cache = {}
        return cache

    def save_cache(self, data):
        with open(self.cache_path, 'w', encoding='utf-8') as f:
            json.dump(data, f)

    def solve_choice(self, question: ChoiceQuestion):
        raw = self.get_answer(question.query()).split('\n')
        raw = list(filter(lambda x: x, raw))
        res: list[str] | str
        if len(raw) == 1:
            res = raw[0]
        else:
            res = raw
        return question.compose(res)

    def solve_match(self, question: FixedMatchQuestion):
        res = self.get_answer(question.query()).split('\n')
        return question.compose(res)

    def solve_freematch(self, question: FreeMatchQuestion):
        res = self.get_answer(question.query()).split('\n')
        res = list(filter(lambda x: x, res))
        return question.compose(res)

    def solve_select(self, question: SelectQuestion) -> tuple[str, str | list[str]]:
        res = self.get_answer(question.query())
        return question.compose(res)

    def solve_fill(self, question: FillQuestion):
        res = self.get_answer(question.query())
        return question.compose(res)

    def solve_new_match(self, question: NewMatchQuestion):
        raw = self.get_answer(question.query())
        res = []
        for raw_row in raw.split('\n'):
            row = []
            for c in raw_row.split('|'):
                cell = c.strip()
                if cell: row.append(cell)
            res.append(row)
        return question.compose(res)
