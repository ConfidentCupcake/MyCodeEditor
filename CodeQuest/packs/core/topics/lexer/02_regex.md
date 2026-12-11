+++
id = "lexer.regex"
title = "Regex tokenizers"
track = "lexer"
requires = ["lexer.tokens"]
+++

::: explain
The quickest real lexer is one regular expression. Write one **named group** per token type, `(?P<NAME>...)`, and join them with `|`. Then `pattern.finditer(text)` walks through the text and yields one `Match` per token.

`match.lastgroup` is the name of the group that matched, which is the token type. `match.group()` is the matched text. A `SKIP` group for whitespace lets you drop spaces instead of turning them into tokens.
:::

::: example
```python
import re

TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>[A-Za-z_]\w*)|(?P<OP>[-+*/()=])|(?P<SKIP>\s+)")
for match in TOKEN_RE.finditer("x = 42 + y"):
    if match.lastgroup != "SKIP":
        print(match.lastgroup, match.group())
```
:::

::: blank id=finditer difficulty=2
Loop over every token match and get the name of the group that matched.
```python
import re

TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<NAME>[A-Za-z_]\w*)|(?P<OP>[-+*/()=])|(?P<SKIP>\s+)")
for match in TOKEN_RE.{?finditer?}("x = 42"):
    kind = match.{?lastgroup?}
```
> `finditer` yields a `Match` per token; `lastgroup` is the name of the named group that matched.
docs: https://docs.python.org/3/library/re.html#re.Match.lastgroup
:::

::: typed id=named_group difficulty=2
How does a named group called `NUMBER` start in a Python regex?
answers: (?P<NUMBER> | (?P<NUMBER>...)
> `(?P<name>...)` is Python's syntax for a named group.
docs: https://docs.python.org/3/library/re.html#regular-expression-syntax
:::

::: output id=findall difficulty=1
What does this print?
```python
import re

print(re.findall(r"\d+", "a1 b22 c333"))
```
answers: ['1', '22', '333']
> `findall` returns the matched strings, not numbers.
docs: https://docs.python.org/3/library/re.html#re.findall
:::

::: choice id=group difficulty=1
What does `match.group()` without arguments return?
- [x] The whole matched text
- [ ] The name of the matching group
- [ ] The start position
- [ ] A list of all groups
> Group 0 is the whole match. `lastgroup` gives the name, `start()` the position.
docs: https://docs.python.org/3/library/re.html#re.Match.group
:::

::: typed id=skip difficulty=1 ignore_case
Which group in this lexer matches whitespace that is thrown away?
```python
TOKEN_RE = re.compile(r"(?P<NUMBER>\d+)|(?P<OP>[-+*/])|(?P<SKIP>\s+)")
```
answers: SKIP
:::

::: line id=compile difficulty=2
Compile a pattern that matches one or more digits.
```python
import re

{?NUMBER = re.compile(r"\d+")?}
print(NUMBER.match("42abc").group())
```
> Compiling once and reusing the pattern object is the normal shape of a regex lexer.
docs: https://docs.python.org/3/library/re.html#re.compile
:::

::: output id=match difficulty=1
What does this print?
```python
import re

print(re.match(r"\d+", "42abc").group())
```
answers: 42
> `match` only matches at the start of the text; `\d+` stops at the first non-digit.
:::