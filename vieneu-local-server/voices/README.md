# Local voice presets

Place an Adam reference clip at:

```text
vieneu-local-server/voices/adam.wav
```

When the file exists, the local server exposes `Adam` in `/voices` with the id
`custom:adam`. You can also point to a file elsewhere with:

```sh
export VIENEU_ADAM_REF_AUDIO=/absolute/path/to/adam.wav
```
