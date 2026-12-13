"""Download everything the project needs under data/ (nothing there is committed)."""

from core.data import convention, ecthr


def main() -> None:
    for task in ecthr.TASKS:
        sizes = {split: len(ecthr.load_split(task, split)) for split in ecthr.SPLITS}
        print(f"ecthr task {task}: {sizes}")

    articles = convention.build()
    print(f"convention: {len(articles)} articles -> {convention.ARTICLES_PATH}")


if __name__ == "__main__":
    main()
