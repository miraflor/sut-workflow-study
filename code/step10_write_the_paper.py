"""
STEP 10  -  WRITE THE PAPER
===========================

The question
    What does the paper say, with every number and every table in its place?

How it works
    The text of the paper is in these files:

        paper/text_part1.tex    title, abstract, Sections 1 to 3
        paper/text_part2.tex    Sections 4 to 6
        paper/text_part3.tex    Sections 7 to 10, references

    They are ordinary LaTeX with marks:

        @@name@@            a number from step 7    (results/numbers_for_the_text.json)
        %%TABLE:name%%      a table from step 8     (paper/tables/name.tex)

    This step joins the parts, puts the numbers and the tables in the
    place of the marks, and writes the paper. The note for readers of the second
    draft is made in the same way from paper/note_text.md.

    To change the wording of the paper, edit paper/text_part*.tex and run this
    step again. Do not edit the written paper: the next run replaces it.

Before it writes, this step
    - runs the checks of step 9 again. If a checked sentence of the paper is no
      longer supported by the results, nothing is written;
    - stops if the numbers of step 7 or the tables of step 8 were made from
      other results than those in results/ now. Then run steps 7 and 8 first.

Reads      paper/text_part1.tex, text_part2.tex, text_part3.tex, paper/note_text.md
           results/numbers_for_the_text.json (step 7), paper/tables/ and paper/figures/ (step 8)
Writes     paper/cs292_sut_workflow_final_draft.tex
           paper/cs292_sut_workflow_final_draft.pdf      (only if pdflatex is installed)
           paper/changes_from_second_draft.md
Run it     python code/step10_write_the_paper.py      (4 seconds)
"""
import re
import shutil
import subprocess

from shared import (PAPER, RESULTS, read_json, read_the_results, fingerprint_of_the_results, as_latex,
                    start_of_step, end_of_step, stop)
from step9_check_the_sentences import all_checks_pass

NAME_OF_THE_PAPER = "cs292_sut_workflow_final_draft"       # the third draft, 21 December 2026
MOST_PASSES_OF_LATEX = 5


def fill_the_marks(text, numbers, for_latex):
    """Replace every @@name@@ by its number, and every %%TABLE:name%% by its table."""
    unknown = set()

    def number_for(mark):
        name = mark.group(1)
        if name not in numbers:
            unknown.add("@@" + name + "@@")
            return mark.group(0)
        return as_latex(numbers[name]) if for_latex else numbers[name]

    def table_for(mark):
        path = PAPER / "tables" / (mark.group(1) + ".tex")
        if not path.exists():
            unknown.add("%%TABLE:" + mark.group(1) + "%%")
            return mark.group(0)
        return path.read_text().rstrip("\n")

    text = re.sub(r"@@([A-Za-z0-9_]+)@@", number_for, text)
    text = re.sub(r"%%TABLE:([a-z0-9_]+)%%", table_for, text)
    if unknown:
        stop("The text has marks without a number or a table: " + ", ".join(sorted(unknown)) + "\n"
             "Add them in step 7 (numbers) or step 8 (tables), or correct the name in the text.")
    return text


def make_the_pdf():
    """Run pdflatex until the references are settled, and remove its working files.

    LaTeX writes the numbers of sections, tables and pages into a working file
    and reads them in its next pass. It says "Rerun" in its log as long as a
    pass changed them. Three passes are enough for this paper.
    """
    if shutil.which("pdflatex") is None:
        print("pdflatex is not installed: the .tex file was written, the PDF was not made.")
        old_pdf = PAPER / (NAME_OF_THE_PAPER + ".pdf")
        if old_pdf.exists():
            print("NOTE: " + old_pdf.name + " is from an earlier run and may not match the new .tex file.")
        return None

    settled = False
    for _ in range(MOST_PASSES_OF_LATEX):
        finished = subprocess.run(["pdflatex", "-interaction=nonstopmode", "-halt-on-error", NAME_OF_THE_PAPER + ".tex"],
                                  cwd=PAPER, capture_output=True, text=True)
        if finished.returncode != 0:
            stop("pdflatex failed. The last lines of its output:\n" + finished.stdout[-1500:])
        log = (PAPER / (NAME_OF_THE_PAPER + ".log")).read_text(errors="replace")
        if "Rerun to get" not in log and "undefined" not in log:
            settled = True
            break
    if not settled:
        stop("After %d passes LaTeX still reports references that are not settled or not defined. "
             "See paper/%s.log." % (MOST_PASSES_OF_LATEX, NAME_OF_THE_PAPER))

    # The note for readers of the second draft says how many pages the paper has.
    pages = re.search(r"Output written on .*\((\d+) pages", log).group(1)
    said_in_the_note = re.search(r"The third draft has (\d+) pages", (PAPER / "note_text.md").read_text())
    if said_in_the_note is not None and said_in_the_note.group(1) != pages:
        stop("The paper has %s pages, but paper/note_text.md says %s. Change the number in the note." % (
            pages, said_in_the_note.group(1)))

    for ending in (".aux", ".log", ".out"):
        working_file = PAPER / (NAME_OF_THE_PAPER + ending)
        if working_file.exists():
            working_file.unlink()
    return PAPER / (NAME_OF_THE_PAPER + ".pdf")


def main():
    start_of_step(10, "Write the paper",
                  "what does the paper say, with every number and table in its place?")

    if not all_checks_pass(read_the_results(), quiet=True):
        stop("Some typed sentences of the paper are not supported by the results (marked FAILED above).\n"
             "Run step 9 to see all checks:  python code/step9_check_the_sentences.py")
    # The numbers and the tables must have been made from the results as they are now.
    numbers = read_json(RESULTS / "numbers_for_the_text.json")
    if numbers.get("fingerprint_of_the_results") != fingerprint_of_the_results():
        stop("results/numbers_for_the_text.json was made from other results than those in results/ now.\n"
             "Run step 7 first:  python code/step7_numbers_for_the_text.py")
    tables_made_from = PAPER / "tables" / "made_from_the_results.txt"
    if not tables_made_from.exists() or tables_made_from.read_text().strip() != fingerprint_of_the_results():
        stop("The tables in paper/tables/ were made from other results than those in results/ now.\n"
             "Run step 8 first:  python code/step8_tables_and_figure.py")

    # ---- The paper ----
    text = "".join((PAPER / ("text_part%d.tex" % part)).read_text() for part in (1, 2, 3))
    paper = PAPER / (NAME_OF_THE_PAPER + ".tex")
    paper.write_text(fill_the_marks(text, numbers, for_latex=True))
    files = [paper]

    pdf = make_the_pdf()
    if pdf is not None:
        files.append(pdf)

    # ---- The note on the changes from the second draft (plain text, so no LaTeX marks) ----
    note = PAPER / "changes_from_second_draft.md"
    note.write_text(fill_the_marks((PAPER / "note_text.md").read_text(), numbers, for_latex=False))
    files.append(note)

    end_of_step(files)


if __name__ == "__main__":
    main()
