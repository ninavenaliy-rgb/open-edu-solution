#!/usr/bin/env python3
"""Direct course solver — bypasses interactive menu."""
import logging
import sys

from log import setup_logging
from automation.autosolver import OpenEduAutoSolver
from solvers.openai_solver import GenericOpenAISolver
from tests.fakes import DummyDescriber

setup_logging()

course_id = sys.argv[1] if len(sys.argv) > 1 else "urfu+HISTRUSCIV+spring_2026"

solver = GenericOpenAISolver()
describer = DummyDescriber()
app = OpenEduAutoSolver(solver, describer)

print(f"Solving course: {course_id}")
app.process_course(course_id)
print("Done.")
