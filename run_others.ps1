$py = "C:\Users\tuyen\AppData\Local\Programs\Python\Python311\python.exe"   # Python 3.11: still has lib2to3 (Python 2 files)

$floor = @('--min-target', '50')                     # the report must use the same floor as the crawl
$sg = @('--search-limit', '5000', '--wait-on-block', '30')
$gh = @('--source', 'github', '--assign', 'signature', '--gh-interval', '20') + $sg
# expand (--max-steps 2, {O,U}_all.json -> {O,U}_expand.json) is skipped here: run it by hand only when needed
# Earlier steps (tf.mixed_precision targets, Sourcegraph #2, GitHub #3 of the other libraries) are done: see git history.

# 1. Cache only (no new searches): re-evaluate every cached hit of the libraries whose milestones changed in the new
#    evolution (scipy, transformers, pytorch). Hits already accepted are skipped; each cached search limit and branch.
$libs = @{ 'scipy' = @(); 'transformers' = @('--allow-from-pretrained'); 'pytorch' = @() }
$branches = @(@(), @('--assign', 'signature'), @('--source', 'github', '--assign', 'signature'))
foreach ($lib in 'scipy', 'transformers', 'pytorch') {
    $extra = $libs[$lib]
    foreach ($limit in '2000', '5000') {
        foreach ($branch in $branches) {
            & $py -m llm_dep.crawling.run --libs $lib @extra @floor --search-limit $limit @branch --reprocess --cached-only
        }
    }
}

# 2. pytorch: last crawled before the 50 floor existed, so the raised mappings (torch.lu, torch.lu_solve,
#    torch.btriunpack -> torch.lu_unpack, register_module_backward_hook, ...) were never searched.
& $py -m llm_dep.crawling.run --libs pytorch @floor @sg                       # Sourcegraph, dependency
& $py -m llm_dep.crawling.run --libs pytorch @floor --assign signature @sg    # Sourcegraph, signature
& $py -m llm_dep.crawling.run --libs pytorch @floor @gh                       # GitHub, signature

# 3. NEED / AFTER, {O,U}_crawled.json, {O,U}_all.json, without the samples beyond the target
& $py -m llm_dep.crawling.report --export --trim-excess @floor
