LAYOUTS = (
    {
        "name": "Letters",
        "rows": (
            "1234567890",
            "qwertyuiop",
            "asdfghjklç",
            "zxcvbnm,.?",
        ),
    },
    {
        "name": "Symbols",
        "rows": (
            "!@#$%^&*()",
            "-_=+[]{}<>",
            "\\|/;:'\",.?",
            "~`€£¥°§ªº©",
        ),
    },
    {
        "name": "Accents",
        "rows": (
            "áàâãäéèêëí",
            "ìîïóòôõöúù",
            "ûüçñýÿæœåø",
            "1234567890",
        ),
    },
)


class KeyboardLayout:
    def __init__(self):
        self.reset()

    @property
    def name(self):
        return LAYOUTS[self.index]["name"]

    def get_rows(self):
        rows = LAYOUTS[self.index]["rows"]
        if self.shift and self.name != "Symbols":
            return tuple(row.upper() for row in rows)
        return rows

    def cycle(self, direction):
        self.index = (self.index + direction) % len(LAYOUTS)

    def toggle_shift(self):
        self.shift = not self.shift

    def reset(self):
        self.index = 0
        self.shift = False
