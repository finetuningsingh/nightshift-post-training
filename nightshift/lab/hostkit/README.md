Scripts and configs for the experimental Glimmer GPU integration. Uploaded to `/opt/lab/hostkit` by `trainer.py` / `model_server.py`.

* `bootstrap.sh` - one-time setup from the operator's verified inputs: Axolotl 0.19.0 and vLLM 0.32.0 environments, pinned Glimmer weights (idempotent, not run on a GPU in this form).
* `stage.sh BUNDLE` - install the pinned public files (IFEvalG, rewards.py) after a sha256 check; writes the `glimmer-*` launchers.
* `run_job.sh` - the job contract (`$LAB_WORK/job.json`, `recipe.tar.gz`, `data/`; result in `$GLIMMER_OUT`, `trial.done` last).
* `serve.sh` - vLLM for the base and adapters (refuses an adapter whose listing hash differs from the control host's).
* `bin/glimmer-axolotl-train`, `bin/glimmer-vllm-up` - the only training entry points for recipes.
* `lib/` - small stdlib helpers (`check_recipe_tar`, `run_with_timeout`, `glimmer_data`, ...). `recipes/reference_rft/` - the reference method.
* `glimmer-qlora-text.yaml` - the harness QLoRA config.

Every script sources `lib/env.sh`; every directory is overridable by `LAB_OPT`, `LAB_WORK`, `LAB_MODELS` (the tests run the scripts against temp directories).
Nothing here selects, reads or stages selection, held-out or test data.

## Inputs you must supply

The repository has no hash lock for the GPU stack and no hashes of the base weights. Prepare a directory and set `LAB_GPU_INPUTS` to its path. The trainer, the scoring server and the `trial`, `outer`, `final` and `score` commands check it before they rent a GPU. `bootstrap.sh` checks it again on the rental.

| Path | Content |
| --- | --- |
| `inputs.sha256` | `<sha256>  <relative path>` for every other file in the directory, and no others |
| `uv.txt` | The `uv` release that installs everything else |
| `axolotl.txt` | `torch==2.12.1`, `torchvision==0.27.1`, `axolotl==0.19.0`, `cut-cross-entropy` and, for the Muse recipe, `flash-attn==2.8.3` |
| `vllm.txt` | `vllm==0.32.0` and `huggingface-hub` |
| `verify.txt` | `nltk==3.10.4`, `langdetect==1.0.9`, `immutabledict==4.3.1` and `absl-py==2.5.1` |
| `weights-<revision>.sha256` | `<sha256>  <relative path>` for every file of the base checkpoint at that revision |
| `nltk_data/` | `tokenizers/punkt`, `tokenizers/punkt_tab`, `corpora/stopwords` and `taggers/averaged_perceptron_tagger_eng`, as folders or `.zip` files |
| `wheels/` | Optional. Wheels you built, such as `cut-cross-entropy` and `flash-attn` |

Check the recipe before renting. The [Muse recipe](../assets/pack_muse_v0/seed/recipe/config.yaml) requests `flash_attention_2`. Include a compatible wheel for `flash-attn==2.8.3` and its hash in the Axolotl lock for that recipe. The standard `pack_v0` uses the [SDPA configuration](glimmer-qlora-text.yaml) and can omit it. The general input check cannot predict the recipe a researcher will submit.

Each `.txt` file is a complete lock. Every package, including indirect ones, is written as `name==version` with `--hash=sha256:` values. The only other options allowed are `https` index URLs. Source distributions are refused, so build a wheel, put it in `wheels/` and add its hash to the lock. The header of `bootstrap.sh` records how the original study installed these packages.

Use a trusted machine with Python 3 and pip. Choose a dedicated location where other users cannot write to the NLTK directory or its parents. The locked uv may need to download Python 3.12. Check its interpreter pins or preinstall Python 3.12 on your image.

Install each lock on a machine you control before you pay for a GPU. The check finds missing, changed and unhashed inputs. It cannot tell whether a lock is complete, whether its wheels match the rental, or whether a package is safe.
