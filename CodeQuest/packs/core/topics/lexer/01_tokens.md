+++
id = "lexer.tokens"
title = "What is a token?"
track = "lexer"
requires = ["python.strings"]
+++

::: explain
A **lexer** (also: tokenizer, scanner) reads text character by character and groups the characters into **tokens**. A token has a **type** and the **text** it covers:

| Text | Type |
|---|---|
| `x` | NAME |
| `=` | OP |
| `3.14` | NUMBER |

A parser never looks at single characters; it reads the token stream. A syntax highlighter is a lexer that gives each token a colour.
:::

::: explain
Python ships its own lexer: the **`tokenize`** module. `tokenize.generate_tokens(readline)` takes a function that returns one line per call, which is exactly what `io.StringIO(text).readline` is. Each result is a `TokenInfo` with `type`, `string`, `start` and `end`. `tokenize.tok_name` turns the numeric type into a name. Keywords such as `def` are NAME tokens: telling keywords apart is left to the parser.
:::

::: example
```python
import io
import tokenize

source = "x = 3.14\n"
for tok in tokenize.generate_tokens(io.StringIO(source).readline):
    print(tokenize.tok_name[tok.type], repr(tok.string))
```
:::

::: typed id=what difficulty=1 ignore_case
A lexer turns text into a stream of ...?
answers: tokens | token
> Characters in, tokens out.
:::

::: typed id=number difficulty=1 ignore_case
`tokenize`: which token type does `3.14` get?
answers: NUMBER | tokenize.NUMBER | token.NUMBER
> Integers, floats and complex numbers are all NUMBER.
docs: https://docs.python.org/3/library/token.html#token.NUMBER
:::

::: typed id=keyword difficulty=2 ignore_case
`tokenize`: which token type does the keyword `def` get?
answers: NAME | tokenize.NAME | token.NAME
> `tokenize` reports keywords as NAME tokens; `keyword.iskeyword()` tells them apart.
docs: https://docs.python.org/3/library/keyword.html#keyword.iskeyword
:::

::: choice id=operator difficulty=2
`tokenize`: what is `tokenize.tok_name[tok.type]` for the token `+`?
- [x] `OP`
- [ ] `PLUS`
- [ ] `NAME`
- [ ] `SYMBOL`
> Every operator has the generic type OP. `tok.exact_type` holds the specific one, `PLUS`.
docs: https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens
:::

::: blank id=generate difficulty=2
Run Python's own lexer over `source`.
```python
import io
import tokenize

source = "x = 3.14\n"
for tok in tokenize.{?generate_tokens?}(io.StringIO(source).{?readline?}):
    print(tokenize.tok_name[tok.type], tok.string)
```
> `generate_tokens` wants a *function* that returns the next line. Pass `readline` itself, without calling it.
docs: https://docs.python.org/3/library/tokenize.html#tokenize.generate_tokens
:::

::: output id=split_fails difficulty=1
What does this print?
```python
print("x=3.14".split())
```
answers: ['x=3.14']
> There is no whitespace, so `split()` returns the whole text as one piece.
:::

::: choice id=why_not_split difficulty=1
Why can't `str.split()` tokenize `x=3.14`?
- [x] The tokens are not separated by spaces
- [ ] `split()` does not work on numbers
- [ ] `split()` needs a regular expression
- [ ] Strings cannot contain `=`
> A real lexer decides where a token ends by looking at the characters themselves, not at spaces.
:::