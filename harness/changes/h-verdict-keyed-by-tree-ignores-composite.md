---
slug: h-verdict-keyed-by-tree-ignores-composite
track: harness
priority: P1
---
# A resubmission whose library composite changed (same tree) keeps the old FAIL verdict and criteria results: nothing re-judges

fork-staging-merges-main-242 (submission 202) and fork-hunter-synth-telegrab-cast-id (submission 203) were resubmitted at their unchanged heads after h-submit-same-head-keeps-frozen-composite landed; both submissions now carry Central 9352e48 (staging, holds bc72caf), but check_result/verdict rows and the criteria 'acc-1 fail @candidate fb58e1624aa3' are keyed by the tree fb58e1624aa3, which is unchanged, so hd shows 'verdict FAIL at <head>' with no run and plans no qa judge: the judged-against Central (97698f7) is not part of the key. Fix: the judged identity is tree plus composite; a changed composite makes the verdict and results not current and plans a judge; test with the two recorded snapshots.
