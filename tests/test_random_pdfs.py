import pytest
from random_pages import HIDDEN, NORMAL, random_pdf

from noctorook.detect.visibility import check_pages
from noctorook.readers.pdf import open_pdf

SEEDS = range(30)


def scan_random(kind, seed):
    # Seeds take turns at upright, rotated, cropped and both.
    data, secret = random_pdf(kind, seed, rotated=seed % 2 == 1, cropped=seed % 4 >= 2)
    findings, _ = check_pages(open_pdf(data, f"{kind.__name__} {seed}"))
    return secret, "".join(f.text for f in findings)


@pytest.mark.parametrize("kind", HIDDEN, ids=lambda kind: kind.__name__)
def test_hidden_text_is_found_and_nothing_else(kind):
    for seed in SEEDS:
        secret, found = scan_random(kind, seed)
        # PDFium can read loose pieces on a rotated page in another order, so compare the letters.
        assert sorted("".join(found.split())) == sorted("".join(secret.split())), f"seed {seed}"


@pytest.mark.parametrize("kind", NORMAL, ids=lambda kind: kind.__name__)
def test_normal_page_raises_no_alarm(kind):
    for seed in SEEDS:
        assert scan_random(kind, seed)[1] == "", f"seed {seed}"
