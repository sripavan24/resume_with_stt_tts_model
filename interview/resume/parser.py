from pathlib import Path
from liteparse import LiteParse

from interview.utils.logger import setup_logger

logger = setup_logger("resume_parser")


def parse_resume(pdf_path: str | Path) -> str:
    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(f"{path} not found.")
    print(f"Parsing resume: {path.name}")
    logger.info("Parsing resume: %s", path.name)

    parser = LiteParse()          # No argument
    result = parser.parse(str(path))   # Parse the file

    text = result.text

    if not text.strip():
        logger.warning("No text extracted.")
        return ""

    logger.info("Extracted %d characters.", len(text))
    print(f"Completed parsing resume: {path.name}")
    return text


def parse_pdf(pdf_path: str | Path) -> str:
    """
    Generic PDF text extraction — identical logic to parse_resume(), used
    for non-resume PDFs (e.g. Job Description uploads) so the intent at
    call sites is clear without duplicating the LiteParse logic.
    """
    path = Path(pdf_path)

    if not path.exists():
        raise FileNotFoundError(f"{path} not found.")
    logger.info("Parsing PDF: %s", path.name)

    parser = LiteParse()
    result = parser.parse(str(path))

    text = result.text

    if not text.strip():
        logger.warning("No text extracted from %s.", path.name)
        return ""

    logger.info("Extracted %d characters from %s.", len(text), path.name)
    return text