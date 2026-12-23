"""One question per task, instead of one per step."""


class Permission:
    def __init__(self, ask):
        self._ask = ask  # shows the question and returns True only when the user clicks Allow
        self.start("")

    def start(self, request):
        self.request, self.granted, self.read_document, self.saw_screen = request, False, False, False
        self.programs = set()  # programs the user allowed in this task

    @property
    def strict(self):
        """True once outside text was read. It could try to give orders, so other steps are asked again."""
        return self.read_document or self.saw_screen

    def __call__(self, step, always=False, inside=None):
        """always=True is for steps that cannot be undone, such as deleting or paying.

        inside is the program a step happens in. After BURDYS has looked at a program, only steps
        in programs the user already allowed go on without a new question."""
        known = inside in self.programs if self.saw_screen else self.granted
        if known and not always and not self.read_document:
            return True
        task = f"\n\nYour task: {self.request[:160]}" if self.request else ""
        if not self._ask(step + task):
            return False
        # Text in a document could try to give orders, so after reading one every step is asked.
        self.granted = not self.read_document
        if inside is not None:
            self.programs.add(inside)
        return True
