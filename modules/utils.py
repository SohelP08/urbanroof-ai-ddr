def save_text_to_file(text, path):

    with open(path, "w", encoding="utf-8") as f:
        f.write(text)