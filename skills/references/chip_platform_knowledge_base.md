# CPU platform knowledge base

The table is intentionally conservative. Unknown fingerprints are returned as
`unknown` by `get_cpu_architecture.py` rather than inferred from a device name.

| product code | platform | topology | source |
| --- | --- | --- | --- |
| `default` | unknown | unknown | fallback |
| `sm8350` | Snapdragon 888 | 1 prime + 3 performance + 4 efficiency | Android SoC public specs |
| `sm8450` | Snapdragon 8 Gen 1 | 1 prime + 3 performance + 4 efficiency | Android SoC public specs |
| `mt6893` | Dimensity 1200 | 1 performance + 3 balanced + 4 efficiency | Android SoC public specs |
