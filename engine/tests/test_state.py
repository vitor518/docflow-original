import threading

from state import StateStore


def test_claim_hash_e_atomico_sob_concorrencia(tmp_path):
    store = StateStore(tmp_path / "s.db")
    results = []

    def worker():
        results.append(store.claim_hash("abc123", "arquivo.pdf"))

    threads = [threading.Thread(target=worker) for _ in range(30)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    # exatamente uma thread "ganha" (None); as outras veem o original
    assert results.count(None) == 1
    assert results.count("arquivo.pdf") == 29


def test_release_permite_nova_tentativa(tmp_path):
    store = StateStore(tmp_path / "s.db")
    assert store.claim_hash("h", "a.pdf") is None
    store.release_hash("h")
    assert store.claim_hash("h", "a.pdf") is None


def test_outbox_ordem_e_estados(tmp_path):
    store = StateStore(tmp_path / "s.db")
    store.enqueue("document", {"n": 1})
    store.enqueue("document", {"n": 2})
    assert [i["payload"]["n"] for i in store.pending()] == [1, 2]
    first = store.pending()[0]["id"]
    store.mark_dead(first)
    assert store.pending_count() == 1
    store.mark_sent(store.pending()[0]["id"])
    assert store.pending_count() == 0


def test_estado_sobrevive_a_reinicio(tmp_path):
    StateStore(tmp_path / "s.db").enqueue("document", {"x": 1})
    assert StateStore(tmp_path / "s.db").pending_count() == 1


def test_enqueue_concorrente_nao_perde_mensagens(tmp_path):
    store = StateStore(tmp_path / "s.db")
    threads = [threading.Thread(target=lambda i=i: store.enqueue("document", {"i": i})) for i in range(50)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert store.pending_count() == 50
