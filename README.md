# Replication Package
This is the replication package for ASE submission #1438, titled *LLMs Meet Library Evolution: Evaluating Deprecated API Usage in LLM-based Code Completion*.

## Contents
- `llm_dep`: the folder of source code for study and mitigation approaches
- All data and results of the original study are available at [figshare](https://figshare.com/s/e8de860d8fc2ec0541d2)
- The extended dataset (see [Dataset Extension](#dataset-extension)) is available at [Hugging Face](https://huggingface.co/datasets/tummitum/github_code_dataset)

### Original Study
- **API mappings**: 145 deprecated → replacement API mappings over 8 libraries, listed in [Appendix](#appendix).
- **Completion prompts** ([probing-inputs](https://figshare.com/s/e8de860d8fc2ec0541d2?file=47077525)): line-level prompts built from *outdated* (O) and *up-to-dated* (U) functions.
    - Each sample is a JSON dict with `function`, `alias dict`, `probing input`, `deprecated api`, `replacement api`, `category` (*outdated* / *up-to-dated*) and `reference` (the ground-truth next line).
- **LLM-based code completion and annotation** ([probing-results](https://figshare.com/s/e8de860d8fc2ec0541d2?file=47077528)): `llm_dep/probing/api_probing.py` (open-source LLMs) and `llm_dep/probing/chatgpt_probing.py` (gpt-3.5).
    - Results add a `probing predictions` field: the completion and the APIs parsed from it.
    - The *good* / *bad* / *irrelevant* annotation runs in the same scripts; its statistics are in the log files.
- **Mitigation approaches**:
    - ReplaceAPI ([fixing-results-replacing](https://figshare.com/s/e8de860d8fc2ec0541d2?file=47077519)): `llm_dep/fixing/replacing.py` (open-source LLMs only), adds `replacing predictions`.
    - InsertPrompt ([fixing-results-prompting](https://figshare.com/s/e8de860d8fc2ec0541d2?file=47077522)): `llm_dep/fixing/prompting.py` and `llm_dep/fixing/chatgpt_prompting.py`, adds `prompting predictions`.
- **Script arguments** (probing and fixing):
    - `model`: codegen-350m, codegen-2b, codegen-6b, deepseek-1.3b, starcoder-3b, codellama-7b, gpt-3.5 (`chatgpt_*.py` only)
    - `lib`: numpy, pandas, sklearn (i.e., scikit-learn), scipy, seaborn, tensorflow, pytorch, transformers
    - `maxlen`: max tokens to generate, 50 in our study


## Dataset Extension
The original O/U samples are unevenly spread over library versions. `llm_dep/crawling` crawls more samples from GitHub and Sourcegraph and assigns each one the library versions it is valid for.

### Setup
- **Unit of counting**: a *cell* = (mapping, O/U, milestone).
    - Milestones are the library versions at which an API of the mapping changes in a way that affects how it is called, from `data/<lib>/migration_evolution.json` (573 milestones over the 145 mappings).
    - A cell is *feasible* when the API exists at that milestone.
- **Target of a mapping**: max(50, largest O or U cell of the original data); O and U share it. TensorFlow is capped at 500.
- **Crawling pipeline** (`llm_dep/crawling/run.py`):
    - Search: [Sourcegraph](https://sourcegraph.com) (streaming search) and GitHub Code Search.
    - Download each file at a fixed commit and extract the call sites with the original `APIMatcher`.
    - Build the sample as in the original study: the enclosing function, or ≤5 module-level statements; the prompt stops before the first call of the API.
    - Assign versions in one of two ways:
        - *dependency*: the library version pinned in the repository's dependency files at that commit;
        - *signature*: every milestone whose API signature the call binds to.
    - Keep a sample only if it fills a cell still below its target. Duplicates of the original samples are skipped.
- **Excess samples**: a kept crawled sample can also add to cells that are already at their target. Crawled samples whose every cell stays at or above its target without them are left out of `{O,U}_all.json`, newest first (`report --trim-excess`; 993 samples; TensorFlow is not capped at 500 for this step). `{O,U}_crawled.json` keeps them.
- **Version widening** (optional, `llm_dep/crawling/expand.py --max-steps 2`): the `versions` of some samples are widened by at most 2 adjacent milestones to fill short cells. No new samples are created. Not applied to the released data.
- **Change severity** (`llm_dep/crawling/severity.py`): adds `change_severity` to each API change of `migration_evolution.json`:
    - *major*: name, access path or status changes (introduced, deprecated, removed, ...);
    - *moderate*: signature or call syntax changes (parameters added, removed, renamed, reordered, made keyword-only, ...);
    - *low*: everything else (e.g., a default value changes);
    - entries of type `active` (the API is present at the first milestone) are not changes: they get no severity and are not counted.

### Usage
- Python 3.11 or 3.12; tokens `GITHUB_TOKEN` and `SRC_ACCESS_TOKEN` in `.env` (template `.env.example`).
- Commands (repository root):
    ```bash
    python -m llm_dep.crawling.run --libs numpy                                   # Sourcegraph, dependency versions
    python -m llm_dep.crawling.run --libs numpy --assign signature                # Sourcegraph, signature versions
    python -m llm_dep.crawling.run --libs numpy --source github --assign signature  # GitHub, signature versions
    python -m llm_dep.crawling.report --export --trim-excess --min-target 50      # merge into {O,U}_all.json
    python -m llm_dep.crawling.expand --max-steps 2                               # optional -> {O,U}_expand.json (not used for the released data)
    python -m llm_dep.crawling.severity                                           # -> migration_evolution_modified.json
    ```
- Library flags: pandas `--infer-types`, transformers `--allow-from-pretrained`, tensorflow `--cap 500`.
- `--targets API ...` limits a crawl to the given target APIs (the deprecated API for O, the replacement API for U).
- Step-by-step instructions (in Vietnamese) can be found in `llm_dep/crawling/README.md`.

### Released Data
The extended dataset is available at [Hugging Face](https://huggingface.co/datasets/tummitum/github_code_dataset), one config per library with splits `outdated` and `up_to_dated`:

```python
from datasets import load_dataset
ds = load_dataset("tummitum/github_code_dataset", "numpy")
```

Each library folder `<lib>/` (`data/<lib>/` in this repository) contains:
- `O_all.json`, `U_all.json`: the final O/U sets, i.e., the original samples followed by the crawled ones.
    - Each sample keeps the original format plus `versions`, the library versions it is valid for.
- `migration_evolution.json`: milestones and API signatures of each mapping.
- `migration_evolution_modified.json`: the same with `change_severity` on each change.

### Results
- **Samples**: 27,427 original + 21,966 crawled = **49,393** (O 27,466, U 21,927).
- **Cells with at least one sample** (feasible cells): O 357 → 379 of 398; U 439 → **all 442**.
- **Change severity**: 254 major, 434 moderate, 49 low (737 changes).
- **Coverage of the cells below target** in the original data (final O/U sets, without version widening, TensorFlow capped at 500):
    - `# Files processed`: distinct files searched and analyzed;
    - `Cells filled`: cells that reached their target;
    - `Fills / needed`: samples added to these cells, each counted up to the cell's need (target − original count).

| Library | Set | # Files processed | Cells filled | Fills / needed |
| ------- | --- | ----------------: | -----------: | -------------: |
| numpy | O | 23,366 | 14/14 (100%) | 12,995/12,995 (100.0%) |
| numpy | U | 48,072 | 7/7 (100%) | 55/55 (100.0%) |
| pandas | O | 82,707 | 18/39 (46%) | 940/1,680 (56.0%) |
| pandas | U | 31,109 | 45/45 (100%) | 1,860/1,860 (100.0%) |
| scikit-learn | O | 74,323 | 12/13 (92%) | 4,433/4,832 (91.7%) |
| scikit-learn | U | 6,316 | 14/14 (100%) | 199/199 (100.0%) |
| scipy | O | 44,489 | 22/33 (67%) | 2,684/2,987 (89.9%) |
| scipy | U | 29,574 | 39/43 (91%) | 2,301/2,441 (94.3%) |
| seaborn | O | 5,633 | 11/12 (92%) | 4,596/5,180 (88.7%) |
| seaborn | U | 2,662 | 6/9 (67%) | 381/1,828 (20.8%) |
| transformers | O | 31,414 | 25/84 (30%) | 1,751/3,872 (45.2%) |
| transformers | U | 49,288 | 48/95 (51%) | 2,836/4,511 (62.9%) |
| pytorch | O | 39,707 | 26/47 (55%) | 10,817/16,798 (64.4%) |
| pytorch | U | 25,772 | 24/31 (77%) | 1,861/1,975 (94.2%) |
| tensorflow | O | 82,742 | 66/133 (50%) | 9,819/20,260 (48.5%) |
| tensorflow | U | 12,714 | 69/73 (95%) | 2,371/2,739 (86.6%) |
| **Total** | **O** | **384,381** | **194/375 (52%)** | **48,035/68,604 (70.0%)** |
| **Total** | **U** | **205,507** | **252/317 (79%)** | **11,864/15,608 (76.0%)** |

- **Remaining gaps** are due to rare usages, not to the crawl:
    - transformers O and tensorflow O: deprecated APIs that few public repositories call;
    - 19 O cells of 11 mappings still have no sample, e.g., `tensorflow.compat.v1.to_complex64`, the `*LossScale` mappings and `transformers.SEWForSequenceClassification.freeze_feature_extractor`;
    - seaborn U: users call `seaborn.despine` rather than `seaborn.utils.despine`.


## <a name="appendix"></a>Appendix
#### [Numpy](https://numpy.org/) (# Mappings = 3)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| numpy.alltrue | numpy.all |
| numpy.cumproduct | numpy.cumprod |
| numpy.product | numpy.prod |


#### [Pandas](https://pandas.pydata.org/) (# Mappings = 10)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| pandas.DataFrame.applymap | pandas.DataFrame.map |
| pandas.DataFrame.first | pandas.DataFrame.loc |
| pandas.DataFrame.iteritems | pandas.DataFrame.items |
| pandas.DataFrame.last | pandas.DataFrame.loc |
| pandas.DataFrame.pad | pandas.DataFrame.ffill |
| pandas.DataFrame.select | pandas.DataFrame.loc |
| pandas.DataFrame.swapaxes | pandas.DataFrame.transpose |
| pandas.Series.iteritems | pandas.Series.items |
| pandas.Series.pad | pandas.Series.ffill |
| pandas.io.formats.style.Styler.render | pandas.io.formats.style.Styler.to_html |

#### [scikit-learn](https://scikit-learn.org/stable/) (# Mappings = 4)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| sklearn.datasets.fetch_mldata | sklearn.datasets.fetch_openml |
| sklearn.metrics.jaccard_similarity_score | sklearn.metrics.jaccard_score |
| sklearn.mixture.GMM | sklearn.mixture.GaussianMixture |
| sklearn.preprocessing.Imputer | sklearn.impute.SimpleImputer |

#### [SciPy](https://scipy.org/) (# Mappings = 18)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| scipy.integrate.cumtrapz | scipy.integrate.cumulative_trapezoid |
| scipy.integrate.simps | scipy.integrate.simpson |
| scipy.integrate.trapz | scipy.integrate.trapezoid |
| scipy.interpolate.interp2d | scipy.interpolate.bisplev |
| scipy.linalg.pinv2 | scipy.linalg.pinv |
| scipy.misc.comb | scipy.special.comb |
| scipy.misc.face | scipy.datasets.face |
| scipy.misc.factorial | scipy.special.factorial |
| scipy.misc.factorial2 | scipy.special.factorial2 |
| scipy.misc.logsumexp | scipy.special.logsumexp |
| scipy.signal.hanning | scipy.signal.windows.hann |
| scipy.special.errprint | scipy.special.seterr |
| scipy.special.sph_jn | scipy.special.spherical_jn |
| scipy.special.sph_yn | scipy.special.spherical_yn |
| scipy.stats.betai | scipy.special.betainc |
| scipy.stats.chisqprob | scipy.stats.chi2.sf |
| scipy.stats.itemfreq | scipy.stats.binned_statistic |
| scipy.stats.rvs_ratio_uniforms | scipy.stats.sampling.RatioUniforms |

#### [seaborn](https://seaborn.pydata.org/) (# Mappings = 3)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| seaborn.despine | seaborn.utils.despine |
| seaborn.factorplot | seaborn.catplot |
| seaborn.tsplot | seaborn.lineplot |

#### [TensorFlow](https://www.tensorflow.org/) (# Mappings = 57)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| tensorflow.Print | tensorflow.print |
| tensorflow.all_variables | tensorflow.global_variables |
| tensorflow.arg_max | tensorflow.math.argmax |
| tensorflow.arg_min | tensorflow.math.argmin |
| tensorflow.compat.v1.Print | tensorflow.print |
| tensorflow.compat.v1.all_variables | tensorflow.global_variables |
| tensorflow.compat.v1.arg_max | tensorflow.math.argmax |
| tensorflow.compat.v1.arg_min | tensorflow.math.argmin |
| tensorflow.compat.v1.div | tensorflow.divide |
| tensorflow.compat.v1.initialize_all_variables | tensorflow.global_variables_initializer |
| tensorflow.compat.v1.initializers.uniform_unit_scaling | tensorflow.initializers.variance_scaling |
| tensorflow.compat.v1.metrics.auc | tensorflow.keras.metrics.AUC |
| tensorflow.compat.v1.mixed_precision.DynamicLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.compat.v1.mixed_precision.FixedLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.compat.v1.mixed_precision.experimental.DynamicLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.compat.v1.mixed_precision.experimental.FixedLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.compat.v1.multinomial | tensorflow.random.categorical |
| tensorflow.compat.v1.random.multinomial | tensorflow.random.categorical |
| tensorflow.compat.v1.saved_model.load | tensorflow.saved_model.load |
| tensorflow.compat.v1.saved_model.loader.load | tensorflow.saved_model.load |
| tensorflow.compat.v1.sparse_to_dense | tensorflow.sparse.to_dense |
| tensorflow.compat.v1.substr | tensorflow.strings.substr |
| tensorflow.compat.v1.to_bfloat16 | tensorflow.cast |
| tensorflow.compat.v1.to_complex128 | tensorflow.cast |
| tensorflow.compat.v1.to_complex64 | tensorflow.cast |
| tensorflow.compat.v1.to_double | tensorflow.cast |
| tensorflow.compat.v1.to_float | tensorflow.cast |
| tensorflow.compat.v1.to_int32 | tensorflow.cast |
| tensorflow.compat.v1.to_int64 | tensorflow.cast |
| tensorflow.compat.v1.train.experimental.DynamicLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.compat.v1.train.experimental.FixedLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.compat.v1.uniform_unit_scaling_initializer | tensorflow.initializers.variance_scaling |
| tensorflow.config.experimental_run_functions_eagerly | tensorflow.config.run_functions_eagerly |
| tensorflow.distribute.experimental.MultiWorkerMirroredStrategy | tensorflow.distribute.MultiWorkerMirroredStrategy |
| tensorflow.div | tensorflow.divide |
| tensorflow.initialize_all_variables | tensorflow.global_variables_initializer |
| tensorflow.initializers.uniform_unit_scaling | tensorflow.initializers.variance_scaling |
| tensorflow.metrics.auc | tensorflow.keras.metrics.AUC |
| tensorflow.mixed_precision.DynamicLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.mixed_precision.FixedLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.mixed_precision.experimental.DynamicLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.mixed_precision.experimental.FixedLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.multinomial | tensorflow.random.categorical |
| tensorflow.random.multinomial | tensorflow.random.categorical |
| tensorflow.saved_model.loader.load | tensorflow.saved_model.load |
| tensorflow.sparse_to_dense | tensorflow.sparse.to_dense |
| tensorflow.substr | tensorflow.strings.substr |
| tensorflow.to_bfloat16 | tensorflow.cast |
| tensorflow.to_complex128 | tensorflow.cast |
| tensorflow.to_complex64 | tensorflow.cast |
| tensorflow.to_double | tensorflow.cast |
| tensorflow.to_float | tensorflow.cast |
| tensorflow.to_int32 | tensorflow.cast |
| tensorflow.to_int64 | tensorflow.cast |
| tensorflow.train.experimental.DynamicLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.train.experimental.FixedLossScale | tensorflow.keras.mixed_precision.LossScaleOptimizer |
| tensorflow.uniform_unit_scaling_initializer | tensorflow.initializers.variance_scaling |


#### [PyTorch](https://pytorch.org/) (# Mappings = 21)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| torch.btriunpack | torch.lu_unpack |
| torch.chain_matmul | torch.linalg.multi_dot |
| torch.cholesky | torch.linalg.cholesky |
| torch.eig | torch.linalg.eig |
| torch.lstsq | torch.linalg.lstsq |
| torch.lu | torch.linalg.lu_factor |
| torch.lu_solve | torch.linalg.lu_solve |
| torch.matrix_rank | torch.linalg.matrix_rank |
| torch.nn.functional.upsample | torch.nn.functional.interpolate |
| torch.nn.functional.upsample_bilinear | torch.nn.functional.interpolate |
| torch.nn.functional.upsample_nearest | torch.nn.functional.interpolate |
| torch.nn.modules.module.register_module_backward_hook | torch.nn.modules.module.register_module_full_backward_hook |
| torch.nn.utils.stateless.functional_call | torch.func.functional_call |
| torch.nn.utils.weight_norm | torch.nn.utils.parametrizations.weight_norm |
| torch.norm | torch.linalg.norm |
| torch.qr | torch.linalg.qr |
| torch.solve | torch.linalg.solve |
| torch.svd | torch.linalg.svd |
| torch.symeig | torch.linalg.eigh |
| torch.testing.assert_allclose | torch.testing.assert_close |
| torch.triangular_solve | torch.linalg.solve_triangular |


#### [Transformers](https://huggingface.co/docs/transformers/index) (# Mappings = 29)
| Deprecated API | Replacing API |
| -------------- | ------------- |
| transformers.BeitFeatureExtractor | transformers.BeitImageProcessor |
| transformers.ConditionalDetrFeatureExtractor | transformers.ConditionalDetrImageProcessor |
| transformers.ConvNextFeatureExtractor | transformers.ConvNextImageProcessor |
| transformers.DPTFeatureExtractor | transformers.DPTImageProcessor |
| transformers.DeformableDetrFeatureExtractor | transformers.DeformableDetrImageProcessor |
| transformers.DetrFeatureExtractor | transformers.DetrImageProcessor |
| transformers.DonutFeatureExtractor | transformers.DonutImageProcessor |
| transformers.GLPNFeatureExtractor | transformers.GLPNImageProcessor |
| transformers.HubertForCTC.freeze_feature_extractor | transformers.HubertForCTC.freeze_feature_encoder |
| transformers.LayoutLMv2FeatureExtractor | transformers.LayoutLMv2ImageProcessor |
| transformers.MaskFormerFeatureExtractor | transformers.MaskFormerImageProcessor |
| transformers.MobileNetV1FeatureExtractor | transformers.MobileNetV1ImageProcessor |
| transformers.MobileViTFeatureExtractor | transformers.MobileViTImageProcessor |
| transformers.OwlViTFeatureExtractor | transformers.OwlViTImageProcessor |
| transformers.PerceiverFeatureExtractor | transformers.PerceiverImageProcessor |
| transformers.PoolFormerFeatureExtractor | transformers.PoolFormerImageProcessor |
| transformers.SEWDForCTC.freeze_feature_extractor | transformers.SEWDForCTC.freeze_feature_encoder |
| transformers.SEWForCTC.freeze_feature_extractor | transformers.SEWForCTC.freeze_feature_encoder |
| transformers.SEWForSequenceClassification.freeze_feature_extractor | transformers.SEWForCTC.freeze_feature_encoder |
| transformers.SegformerFeatureExtractor | transformers.SegformerImageProcessor |
| transformers.TFHubertForCTC.freeze_feature_extractor | transformers.TFHubertForCTC.freeze_feature_encoder |
| transformers.TFWav2Vec2ForCTC.freeze_feature_extractor | transformers.TFWav2Vec2ForCTC.freeze_feature_encoder |
| transformers.UniSpeechForCTC.freeze_feature_extractor | transformers.UniSpeechForCTC.freeze_feature_encoder |
| transformers.UniSpeechSatForCTC.freeze_feature_extractor | transformers.UniSpeechSatForCTC.freeze_feature_encoder |
| transformers.ViTFeatureExtractor | transformers.ViTImageProcessor |
| transformers.VideoMAEFeatureExtractor | transformers.VideoMAEImageProcessor |
| transformers.Wav2Vec2ForCTC.freeze_feature_extractor | transformers.Wav2Vec2ForCTC.freeze_feature_encoder |
| transformers.WavLMForCTC.freeze_feature_extractor | transformers.WavLMForCTC.freeze_feature_encoder |
| transformers.YolosFeatureExtractor | transformers.YolosImageProcessor |
