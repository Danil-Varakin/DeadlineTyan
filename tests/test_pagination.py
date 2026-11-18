from bot.keyboards.callbacks import Nav, Section
from bot.keyboards.pagination import paginate, pagination_row


def test_paginate_splits_and_clamps():
    items = list(range(13))
    assert paginate(items, 0, 6).items == [0, 1, 2, 3, 4, 5]
    last = paginate(items, 2, 6)
    assert (last.items, last.page, last.pages) == ([12], 2, 3)
    assert paginate(items, 99, 6).page == 2  # устаревшая кнопка
    assert paginate([], 0).pages == 1


def test_pagination_row():
    def make(p):
        return Nav(section=Section.disc, page=p)

    assert pagination_row(paginate(list(range(3)), 0), make) == []
    middle = pagination_row(paginate(list(range(20)), 1, 6), make)
    assert [b.text for b in middle] == ["«", "2/4", "»"]
    assert middle[0].callback_data == "nav:d:0:0"
    first = pagination_row(paginate(list(range(20)), 0, 6), make)
    assert [b.text for b in first] == ["1/4", "»"]
