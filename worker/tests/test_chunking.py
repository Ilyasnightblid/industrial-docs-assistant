from worker_service.chunking import MAX_TOKENS, Block, chunk_blocks


def words(text):
    return len(text.split())


def test_sections_stay_separate_and_keep_their_pages():
    chunks = chunk_blocks(
        [Block("A", "un", 1), Block("A", "deux", 2), Block("B", "trois", 3)], words
    )
    assert [(c.heading_path, c.page_start, c.page_end) for c in chunks] == [
        ("A", 1, 2),
        ("B", 3, 3),
    ]


def test_long_section_is_split_with_overlap():
    blocks = [Block("A", f"p{i} " + "mot " * 39 + "fin.", None) for i in range(30)]
    chunks = chunk_blocks(blocks, words)
    assert len(chunks) > 1
    assert all(c.token_count <= MAX_TOKENS for c in chunks)
    assert chunks[1].content.split("\n")[0] == chunks[0].content.split("\n")[-1]


def test_table_is_kept_whole():
    table = "\n".join("| a | b |" for _ in range(300))
    chunks = chunk_blocks([Block("A", table, 1, is_table=True)], words)
    assert len(chunks) == 1
