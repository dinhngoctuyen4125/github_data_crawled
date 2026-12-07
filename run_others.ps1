$py = "C:\Users\tuyen\AppData\Local\Programs\Python\Python311\python.exe"   # Python 3.11: still has lib2to3 (Python 2 files)

$floor = @('--min-target', '50')                     # the report must use the same floor as the crawl
$gh = @('--source', 'github', '--assign', 'signature', '--search-limit', '5000', '--wait-on-block', '30', '--gh-interval', '20')

# tf.mixed_precision.{Dynamic,Fixed}LossScale (O): never crawled before (their only cell, 2.4.0, was not open on the old path)
$mp = @('tensorflow.mixed_precision.DynamicLossScale', 'tensorflow.mixed_precision.FixedLossScale')
$tf = @('--libs', 'tensorflow', '--cap', '500', '--cache', 'cache_tensorflow', '--kinds', 'O', '--targets') + $mp
& $py -m llm_dep.crawling.run @tf @floor --search-limit 5000 --wait-on-block 30                    # Sourcegraph, dependency
& $py -m llm_dep.crawling.run @tf @floor --assign signature --search-limit 5000 --wait-on-block 30  # Sourcegraph, signature
& $py -m llm_dep.crawling.run @tf @floor @gh                                                       # GitHub, signature

# Sourcegraph #2 first: queries the signature branch never ran (transformers: #1 only, at limit 2000; tensorflow: targets not reached)
& $py -m llm_dep.crawling.run --libs transformers --allow-from-pretrained @floor --assign signature --search-limit 5000 --wait-on-block 30   # #2
& $py -m llm_dep.crawling.run --libs tensorflow --cap 500 --cache cache_tensorflow @floor --assign signature --search-limit 5000 --wait-on-block 30   # #2
& $py -m llm_dep.crawling.report --export @floor
# & $py -m llm_dep.crawling.expand --max-steps 2                                   # {O,U}_all.json -> {O,U}_expand.json   # skipped: run by hand only when needed

# GitHub #3 (~2-3 queries/hour under the current rate limit), highest yield per query first
& $py -m llm_dep.crawling.run --libs scipy @floor @gh                                               # #3
& $py -m llm_dep.crawling.run --libs transformers --allow-from-pretrained @floor @gh                # #3
& $py -m llm_dep.crawling.run --libs tensorflow --cap 500 --cache cache_tensorflow @floor @gh       # #3
& $py -m llm_dep.crawling.run --libs pandas scikit-learn --infer-types @floor @gh                   # #3, --infer-types only acts on pandas
& $py -m llm_dep.crawling.report --export @floor
# & $py -m llm_dep.crawling.expand --max-steps 2                                   # {O,U}_all.json -> {O,U}_expand.json   # skipped: run by hand only when needed
