+++
id = "python.json"
title = "Saving data as JSON"
track = "python"
+++

::: explain
**JSON** is text that looks like Python literals: objects `{}`, arrays `[]`, strings, numbers, `true`/`false`/`null`. Code Quest saves your progress as JSON.

The `json` module has two pairs of functions. The ones ending in **s** work with **strings**; the others work with open **files**:

| String | File |
|---|---|
| `json.dumps(obj)` → `str` | `json.dump(obj, file)` |
| `json.loads(text)` → object | `json.load(file)` |
:::

::: example
```python
import json

data = {"xp": 120, "lessons": ["python.strings"]}
text = json.dumps(data, indent=2)
print(text)
print(json.loads(text)["xp"])  # 120
```
:::

::: typed id=module difficulty=1
Which standard-library module reads and writes JSON?
answers: json
docs: https://docs.python.org/3/library/json.html
:::

::: blank id=dumps difficulty=1
Serialize the rendered editor text to a JSON string.
```python
payload = {?json?}.dumps(self.renderer(self.editor.{?text|toPlainText?}()))
```
> `json.dumps` returns a `str`. QScintilla's editor returns its content with `text()`; a `QPlainTextEdit` uses `toPlainText()`.
docs: https://docs.python.org/3/library/json.html#json.dumps
:::

::: choice id=dump_file difficulty=1
Which function writes JSON directly into an open file?
- [x] `json.dump`
- [ ] `json.dumps`
- [ ] `json.write`
- [ ] `json.save`
> No `s`: file. With `s`: string.
docs: https://docs.python.org/3/library/json.html#json.dump
:::

::: output id=dumps_output difficulty=2
What does this print?
```python
import json

print(json.dumps({"a": [1, 2]}))
```
answers: {"a": [1, 2]}
> JSON always uses double quotes, so the dict is written with `"a"`, not `'a'`.
:::

::: output id=loads_index difficulty=1
What does this print?
```python
import json

print(json.loads("[1, 2, 3]")[-1])
```
answers: 3
> `loads` turns the JSON array into a Python `list`; `[-1]` is its last element.
:::

::: blank id=read_file difficulty=2
Read `progress.json` and turn its text into Python objects.
```python
import json
from pathlib import Path

data = json.{?loads?}(Path("progress.json").{?read_text?}(encoding="utf-8"))
```
> `Path.read_text()` returns the whole file as a `str`, so the string version `loads` fits.
docs: https://docs.python.org/3/library/pathlib.html#pathlib.Path.read_text
:::