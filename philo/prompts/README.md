# Persona overrides

The five built-in philosophers live in `agents/*.py` (one module each). This
folder is where **optional** YAML overrides go: a file here with the same `name`
replaces that built-in, a new `name` adds a persona.

```yaml
name: Nietzsche
display_name: 尼采
prompt: |-
  你是尼采……
```

Nothing else to do — the desktop app and the CLI read this folder on start.
