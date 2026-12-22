import pytest

from wiki.store import Access, WikiError, fold

CLAUDE = Access(author="Claude")


def test_fold_keeps_length():
    sample = "Zażółć gęślą JAŹŃ — İ ß √2"
    assert len(fold(sample)) == len(sample)
    assert fold("Łódź") == "lodz"


def test_search_ignores_accents_and_endings(store):
    folder = store.ensure_folder("Studia/Algebra")
    store.create_page(folder, "Notatki", "Mnożenie macierzy nie jest przemienne.")
    for query in ("macierz", "macierzami", "mnozenie macierzy", "MNOŻENIA"):
        assert [f["path"] for f in store.search(query)] == ["Studia/Algebra/Notatki"], query
    assert "macierzy" in store.search("macierz")[0]["snippet"]
    assert store.search("nginx") == []
    assert store.search('" OR *') == []


def test_search_splits_file_names(store):
    store.save_file(None, "AlgebraW05.pdf", b"%PDF")
    assert store.search("algebra w05")


def test_autosave_joins_but_other_authors_do_not(store):
    page = store.create_page(None, "A", "1")
    for body in ("2", "3"):
        page = store.write_page(page["id"], body, page["rev"])
    assert len(store.versions(page["id"])) == 1
    page = store.write_page(page["id"], "4", page["rev"], CLAUDE)
    page = store.write_page(page["id"], "5", page["rev"])
    assert [v["author"] for v in store.versions(page["id"])] == ["Ty", "Claude", "Ty"]
    page = store.restore_version(page["id"], 2)
    assert store.current(page["id"])["body"] == "4" and len(store.versions(page["id"])) == 4


def test_stale_write_is_refused(store):
    page = store.create_page(None, "A", "1")
    store.write_page(page["id"], "2", page["rev"], CLAUDE)
    with pytest.raises(WikiError) as error:
        store.write_page(page["id"], "3", page["rev"])
    assert error.value.status == 409
    assert store.current(page["id"])["body"] == "2"


def test_uploading_a_file_always_keeps_the_old_one(store):
    node, outcome = store.save_file(None, "a.bin", b"\0one")
    assert outcome == "created"
    assert store.save_file(None, "a.bin", b"\0one")[1] == "unchanged"
    assert store.save_file(None, "a.bin", b"\0two")[1] == "updated"
    old = store.current(node["id"], 1)
    assert store.blob_path(old["sha"]).read_bytes() == b"\0one"


def test_trash_restore_and_purge(store):
    folder = store.ensure_folder("X/Y")
    node, _ = store.save_file(folder, "a.bin", b"\0abc")
    blob = store.blob_path(store.current(node["id"])["sha"])
    top = store.find("X")
    store.trash(top["id"])
    assert store.tree() == [] and store.search("a.bin") == []
    store.ensure_folder("X")
    restored = store.untrash(top["id"])
    assert restored["name"] == "X (2)"
    assert store.find("X (2)/Y/a.bin")
    store.trash(top["id"])
    store.purge(top["id"])
    assert store.trashed() == [] and not blob.exists()


def test_folder_cannot_go_into_itself(store):
    inner = store.ensure_folder("X/Y")
    with pytest.raises(WikiError):
        store.update(store.find("X")["id"], parent_id=inner)


def test_nfd_names_are_the_same_name(store):
    store.save_file(None, "Wykłád.pdf".replace("á", "a\u0301"), b"1")
    assert store.find("Wykłád.pdf")


def test_backlinks(store):
    page = store.create_page(None, "Kopia zapasowa", "")
    store.create_page(None, "B", "Patrz [[kopia zapasowa|tutaj]].")
    assert [b["name"] for b in store.backlinks(page["id"])] == ["B"]
