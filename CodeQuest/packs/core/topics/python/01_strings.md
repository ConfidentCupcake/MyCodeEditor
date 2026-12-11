+++
id = "python.strings"
title = "Strings, slices and bytes"
track = "python"
+++

::: explain
A **string** (`str`) is an immutable sequence of Unicode characters. Everything a lexer does starts here: looking at one character, cutting out a piece, splitting at whitespace.

- `text[i]` is one character, `text[start:end]` is a **slice** (the end is not included).
- `text.split()` cuts at runs of whitespace, `text.strip()` removes whitespace at both ends.
- `text.encode("utf-8")` turns characters into **bytes**. `ö` needs two bytes, so `len()` of the bytes can be larger than `len()` of the string. QScintilla counts bytes, which is why MyCodeEditor's lexer does too.
:::

::: example
```python
text = "def main():"
print(text[0:3])          # def
print(text.split("("))    # ['def main', '):']
print(len("Größe"), len("Größe".encode("utf-8")))  # 5 7
```
:::

::: output id=slice difficulty=1
What does this print?
```python
print("lexer"[1:4])
```
answers: exe
> Index 1 is `e`, the slice stops before index 4: `e`, `x`, `e`.
docs: https://docs.python.org/3/library/stdtypes.html#common-sequence-operations
:::

::: output id=reversed difficulty=1
What does this print?
```python
print("".join(reversed("lexer")))
```
answers: rexel
> `reversed()` yields the characters from the end; `"".join()` glues them back into one string.
docs: https://docs.python.org/3/library/functions.html#reversed
:::

::: typed id=split_name difficulty=1
Which `str` method splits `"def main ( )"` into `['def', 'main', '(', ')']`?
answers: split | str.split | .split
> Without an argument, `split()` cuts at every run of whitespace and drops empty pieces.
docs: https://docs.python.org/3/library/stdtypes.html#str.split
:::

::: blank id=split_call difficulty=1
Split the source at whitespace.
```python
words = "def main ( )".{?split?}()
```
> `split()` is the simplest possible lexer, but only works when every token is surrounded by spaces.
:::

::: choice id=partition difficulty=2
What does `"a,b".partition(",")` return?
- [x] `('a', ',', 'b')`
- [ ] `['a', 'b']`
- [ ] `('a', 'b')`
- [ ] `'a'`
> `partition` always returns a 3-tuple: the part before, the separator, the part after.
docs: https://docs.python.org/3/library/stdtypes.html#str.partition
:::

::: line id=strip difficulty=1
Remove the spaces at both ends of `name` and store the result in `clean`.
```python
name = "  lexer  "
{?clean = name.strip()?}
print(clean)
```
> `strip()` returns a new string; strings are immutable, so `name` itself does not change.
docs: https://docs.python.org/3/library/stdtypes.html#str.strip
:::

::: output id=utf8_bytes difficulty=2
What does this print?
```python
print(len("Größe".encode("utf-8")))
```
answers: 7
> `G`, `r` and `e` take one byte each, `ö` and `ß` take two: 1 + 1 + 2 + 2 + 1 = 7. Five characters, seven bytes.
docs: https://docs.python.org/3/howto/unicode.html#encodings
:::