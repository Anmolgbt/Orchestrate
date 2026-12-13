# Evaluation report

Cases evaluated: 500. Verdicts: PASS 332, WARN 168, FAIL 0.
Run modes: {'solver': 500}.

Layer 1 (deterministic, every case) re-runs the planner's validator, recomputes every metric from the store, checks that every citation exists, is dated on or before `as_of` and was returned by a tool in that case's trace, checks budget reconciliation, test-feasibility arithmetic, grounding of numbers quoted in the rationale, compliance verdicts for conditional sign-offs, and that requested outputs (tests, creative details) are present. Layer 3 (LLM judge) grades Evidence, Reasoning and Decision; it can downgrade a PASS to WARN but cannot overturn a deterministic FAIL.

## Consensus between the agent and the deterministic solver

- No agent traces in this run (solver mode): the plan is the solver's by construction.

Layer 3 was not run for this report (`--judge` not set); verdicts below are from the deterministic layer.

## Failure-mode taxonomy (layer 1 findings, ids and numbers masked)

- 85 × question asks about a creative detail but creative_recommendations_json is empty
- 48 × question asks about a test/comparison but comparisons_json is empty
- 41 × #@#: conditional sign-off # funded without a compliance verdict
- 2 × twin of # differs in 'football-season first-app-session' vs 'Battle Royale first-session' 
- 2 × twin of # differs in 'views-without-conversions creative and' vs 'first sandbox publish wa
- 2 × twin of # differs in 'Apple Watch close-up.' vs 'AirPods Max # creative.' but funds the sa
- 2 × twin of # differs in 'first app order browsing' vs 'early-access drop' but funds the same 
- 2 × twin of # differs in 'weekend retailer availability' vs 'festive get-together' but funds t
- 2 × ungrounded numbers in rationale/findings: [#]
- 2 × twin of # differs in 'cost' vs 'AI factory build' but funds the same ads
- 2 × twin of # differs in 'QuietComfort' vs '' but funds the same ads
- 2 × twin of # differs in 'scheduled-post preview wording' vs 'calendar-first text proof' but f
- 2 × twin of # differs in 'Country Home play-focused creative.' vs 'Cozy Cottage unboxing or gi
- 2 × twin of # differs in 'Parbhani participating' vs 'Panchvati, Nashik' but funds the same ad
- 1 × ungrounded numbers in rationale/findings: [#, #]

## Per-case verdicts

| case_id | verdict | Evidence | Reasoning | Decision | reason | key steps |
|---|---|---|---|---|---|---|
| case_36 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_37 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 30 |
| case_38 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_41 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_43 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_44 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_46 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_47 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_48 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_49 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_50 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 51 |
| case_52 | WARN | PASS | PASS | WARN | ad_71@scope_191: conditional sign-off ad-limit_703 funded without a compliance verdict; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_54 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 10 |
| case_55 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 60 |
| case_57 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_58 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_59 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_60 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_61 | WARN | PASS | PASS | WARN | twin of case_257 differs in 'football-season first-app-session' vs 'Battle Royale first-session' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_62 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_63 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 14 |
| case_64 | WARN | PASS | PASS | WARN | twin of case_572 differs in 'views-without-conversions creative and' vs 'first sandbox publish walkthrough' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_65 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_67 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_68 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_70 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_71 | WARN | PASS | PASS | WARN | ad_201@scope_1094: conditional sign-off ad-limit_820 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_72 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_73 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_74 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_75 | WARN | PASS | PASS | WARN | ad_54@scope_1102: conditional sign-off ad-limit_638 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_76 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_77 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_78 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_80 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_81 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_82 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_83 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 78 |
| case_85 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_86 | WARN | PASS | PASS | WARN | ad_208@scope_1106: conditional sign-off ad-limit_867 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_87 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 65 |
| case_88 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 2 allocation(s), unallocated 17 |
| case_89 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_90 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_91 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 27 |
| case_93 | WARN | PASS | PASS | WARN | ad_215@scope_1108: conditional sign-off ad-limit_904 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_94 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_99 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_100 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_101 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_102 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_103 | WARN | PASS | PASS | WARN | ad_54@scope_1115: conditional sign-off ad-limit_647 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_106 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_107 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_109 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 68 |
| case_111 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_112 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_113 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 65 |
| case_114 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_115 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_116 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_117 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_118 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 78 |
| case_119 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 65 |
| case_121 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 62 |
| case_122 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 2 allocation(s), unallocated 37 |
| case_123 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_124 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 73 |
| case_126 | WARN | PASS | PASS | WARN | ad_199@scope_1120: conditional sign-off ad-limit_807 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_127 | WARN | PASS | PASS | WARN | ad_197@scope_1122: conditional sign-off ad-limit_796 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_128 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_129 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 70 |
| case_131 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_132 | WARN | PASS | PASS | WARN | twin of case_516 differs in 'Apple Watch close-up.' vs 'AirPods Max 2 creative.' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_133 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_134 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_135 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_138 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 2 allocation(s), unallocated 46 |
| case_139 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 80 |
| case_140 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_141 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_142 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_143 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_145 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_147 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_148 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 60 |
| case_149 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_150 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 28 |
| case_151 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_152 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_153 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 43 |
| case_155 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_156 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 28 |
| case_157 | WARN | PASS | PASS | WARN | twin of case_242 differs in 'first app order browsing' vs 'early-access drop' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_158 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_160 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_161 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_162 | WARN | PASS | PASS | WARN | ad_75@scope_1146: conditional sign-off ad-limit_686 funded without a compliance verdict; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_164 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_165 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_166 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_168 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 73 |
| case_169 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_170 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_171 | WARN | PASS | PASS | WARN | twin of case_581 differs in 'weekend retailer availability' vs 'festive get-together' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_172 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 78 |
| case_173 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_175 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_176 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_177 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_178 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_179 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_180 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_182 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 63 |
| case_183 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_184 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_188 | WARN | PASS | PASS | WARN | ad_33@scope_1156: conditional sign-off ad-limit_665 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_189 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_190 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_191 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 75 |
| case_192 | WARN | PASS | PASS | WARN | ad_201@scope_1161: conditional sign-off ad-limit_826 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_193 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_195 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_196 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_197 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 13 |
| case_198 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_199 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_200 | WARN | PASS | WARN | WARN | ungrounded numbers in rationale/findings: [52.0, 528.0]; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_201 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 45 |
| case_202 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_205 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_207 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_208 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_209 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_210 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 63 |
| case_211 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_212 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 43 |
| case_213 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_214 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_215 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_216 | WARN | PASS | PASS | WARN | ad_195@scope_1169: conditional sign-off ad-limit_783 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_217 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_218 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_219 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_221 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_222 | WARN | PASS | WARN | WARN | ungrounded numbers in rationale/findings: [226.0]; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_224 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_225 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 75 |
| case_226 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_227 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 78 |
| case_228 | WARN | PASS | PASS | WARN | ad_199@scope_1174: conditional sign-off ad-limit_813 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_229 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_231 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_232 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 68 |
| case_233 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 44 |
| case_234 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_235 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 65 |
| case_236 | WARN | PASS | PASS | WARN | ad_12@scope_1179: conditional sign-off ad-limit_629 funded without a compliance verdict; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_237 | WARN | PASS | PASS | WARN | ad_21@scope_1181: conditional sign-off ad-limit_677 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_238 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_240 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_241 | WARN | PASS | PASS | WARN | ad_210@scope_1186: conditional sign-off ad-limit_880 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_242 | WARN | PASS | PASS | WARN | twin of case_157 differs in 'first app order browsing' vs 'early-access drop' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_243 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_244 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_245 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_246 | WARN | PASS | PASS | WARN | ad_207@scope_1190: conditional sign-off ad-limit_856 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_247 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 13 |
| case_249 | WARN | PASS | PASS | WARN | ad_193@scope_792: conditional sign-off ad-limit_772 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_250 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_251 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_253 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_254 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 80 |
| case_255 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_256 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 25 |
| case_257 | WARN | PASS | PASS | WARN | twin of case_61 differs in 'football-season first-app-session' vs 'Battle Royale first-session' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_258 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 2 allocation(s), unallocated 35 |
| case_260 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 60 |
| case_261 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 25 |
| case_263 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 68 |
| case_264 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_265 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 40 |
| case_266 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 30 |
| case_267 | WARN | PASS | PASS | WARN | twin of case_276 differs in 'cost' vs 'AI factory build' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_268 | WARN | PASS | PASS | WARN | ad_203@scope_1196: conditional sign-off ad-limit_832 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_270 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_272 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_273 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_274 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_275 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 25 |
| case_276 | WARN | PASS | PASS | WARN | twin of case_267 differs in 'cost' vs 'AI factory build' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_277 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_281 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_282 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_283 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_285 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_287 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_288 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_289 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_290 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 80 |
| case_291 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_293 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_294 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_295 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_296 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_297 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_298 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 75 |
| case_299 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_300 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_302 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_303 | WARN | PASS | PASS | WARN | ad_33@scope_1225: conditional sign-off ad-limit_668 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_304 | WARN | PASS | PASS | WARN | twin of case_610 differs in 'QuietComfort' vs '' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_305 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_306 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_307 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 9 |
| case_308 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 8 |
| case_309 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_311 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 60 |
| case_312 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_313 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_314 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_315 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_316 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_317 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_318 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_319 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_320 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_322 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_323 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_325 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_326 | WARN | PASS | PASS | WARN | twin of case_599 differs in 'scheduled-post preview wording' vs 'calendar-first text proof' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_327 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 60 |
| case_328 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_329 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_330 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 33 |
| case_331 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_332 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_333 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_334 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 33 |
| case_335 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 75 |
| case_336 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_337 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_339 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_340 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_342 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_343 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_346 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_347 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_348 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_349 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_350 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_351 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_352 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 71 |
| case_353 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 2 allocation(s), unallocated 35 |
| case_354 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_355 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_358 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_359 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_360 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_361 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_362 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_364 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_365 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_366 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 73 |
| case_367 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 65 |
| case_370 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 80 |
| case_371 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_372 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_374 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 37 |
| case_375 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_376 | WARN | PASS | PASS | WARN | ad_205@scope_1263: conditional sign-off ad-limit_843 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_377 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_378 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_379 | WARN | PASS | PASS | WARN | ad_207@scope_1268: conditional sign-off ad-limit_862 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_380 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_382 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_383 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_384 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_385 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 65 |
| case_386 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_387 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_388 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_389 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_390 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 75 |
| case_391 | WARN | PASS | PASS | WARN | ad_220@scope_1275: conditional sign-off ad-limit_940 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_392 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_393 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_394 | WARN | PASS | PASS | WARN | ad_193@scope_896: conditional sign-off ad-limit_778 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_395 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_396 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 25 |
| case_397 | WARN | PASS | PASS | WARN | ad_208@scope_1277: conditional sign-off ad-limit_873 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_398 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_399 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_400 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_401 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_402 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_404 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_406 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 73 |
| case_407 | WARN | PASS | PASS | WARN | twin of case_451 differs in 'Country Home play-focused creative.' vs 'Cozy Cottage unboxing or gift-focused co' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_408 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_409 | WARN | PASS | PASS | WARN | ad_213@scope_1281: conditional sign-off ad-limit_897 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_411 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_412 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_413 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_414 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 41 |
| case_415 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_416 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_417 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_418 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_419 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 25 |
| case_421 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_422 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_423 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 70 |
| case_424 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_425 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_426 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 2 allocation(s), unallocated 46 |
| case_427 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_429 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 0 allocation(s), unallocated 140 |
| case_430 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 38 |
| case_431 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_432 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 68 |
| case_433 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 30 |
| case_434 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_435 | WARN | PASS | PASS | WARN | ad_220@scope_1289: conditional sign-off ad-limit_946 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_436 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 73 |
| case_437 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_438 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_440 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 7 |
| case_441 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 25 |
| case_442 | WARN | PASS | WARN | PASS | ungrounded numbers in rationale/findings: [6.67] | solver pipeline; 2 allocation(s), unallocated 20 |
| case_443 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_444 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 25 |
| case_446 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 2 allocation(s), unallocated 54 |
| case_447 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_448 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_449 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_450 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_451 | WARN | PASS | PASS | WARN | twin of case_407 differs in 'Country Home play-focused creative.' vs 'Cozy Cottage unboxing or gift-focused co' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_452 | WARN | PASS | PASS | WARN | twin of case_595 differs in 'Parbhani participating' vs 'Panchvati, Nashik' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_453 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_454 | WARN | PASS | PASS | WARN | ad_215@scope_1299: conditional sign-off ad-limit_910 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_455 | WARN | PASS | PASS | WARN | ad_216@scope_1301: conditional sign-off ad-limit_921 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_456 | WARN | PASS | PASS | WARN | ad_195@scope_1303: conditional sign-off ad-limit_789 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_457 | WARN | PASS | PASS | WARN | ad_167@scope_189: conditional sign-off ad-limit_706 funded without a compliance verdict; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_458 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_459 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 30 |
| case_460 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_461 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_462 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_463 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 28 |
| case_464 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_465 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_466 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_467 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_468 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_469 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_470 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 0 allocation(s), unallocated 135 |
| case_471 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_472 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 28 |
| case_473 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 78 |
| case_474 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_477 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 14 |
| case_479 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_480 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_481 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_482 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 68 |
| case_483 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_484 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_485 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_486 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_487 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 60 |
| case_488 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_490 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 41 |
| case_491 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_492 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 78 |
| case_494 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_495 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_497 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_498 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 73 |
| case_499 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_500 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_501 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_502 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_503 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_505 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 40 |
| case_507 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_510 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_512 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 28 |
| case_513 | WARN | PASS | PASS | WARN | ad_102@scope_1323: conditional sign-off ad-limit_659 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_514 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_515 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_516 | WARN | PASS | PASS | WARN | twin of case_132 differs in 'Apple Watch close-up.' vs 'AirPods Max 2 creative.' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_517 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_518 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_519 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_520 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 7 |
| case_521 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_522 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_523 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 15 |
| case_525 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 70 |
| case_526 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 30 |
| case_528 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_529 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 28 |
| case_531 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_532 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_533 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_534 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_535 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_536 | WARN | PASS | PASS | WARN | ad_205@scope_1333: conditional sign-off ad-limit_849 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_537 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 30 |
| case_538 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_539 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_541 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_542 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_543 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_544 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_545 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 65 |
| case_546 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 38 |
| case_547 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_548 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_550 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_551 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_552 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 35 |
| case_553 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_554 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_555 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 70 |
| case_556 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 38 |
| case_557 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_559 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_561 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_562 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_565 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_567 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_568 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_569 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_570 | WARN | PASS | PASS | WARN | ad_12@scope_1335: conditional sign-off ad-limit_632 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_571 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 68 |
| case_572 | WARN | PASS | PASS | WARN | twin of case_64 differs in 'views-without-conversions creative and' vs 'first sandbox publish walkthrough' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_573 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_574 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_575 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 40 |
| case_576 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 68 |
| case_577 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_578 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 70 |
| case_579 | WARN | PASS | PASS | WARN | ad_210@scope_1342: conditional sign-off ad-limit_886 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_580 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_581 | WARN | PASS | PASS | WARN | twin of case_171 differs in 'weekend retailer availability' vs 'festive get-together' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_582 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_584 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 45 |
| case_585 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 40 |
| case_586 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 16 |
| case_587 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_588 | WARN | PASS | PASS | WARN | ad_219@scope_1353: conditional sign-off ad-limit_933 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_589 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_590 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_591 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 43 |
| case_592 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 57 |
| case_593 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_595 | WARN | PASS | PASS | WARN | twin of case_452 differs in 'Parbhani participating' vs 'Panchvati, Nashik' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_596 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_597 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 63 |
| case_598 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 65 |
| case_599 | WARN | PASS | PASS | WARN | twin of case_326 differs in 'scheduled-post preview wording' vs 'calendar-first text proof' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_600 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_601 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty; question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_602 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_603 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_604 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_605 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 38 |
| case_606 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_607 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_608 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_609 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 65 |
| case_610 | WARN | PASS | PASS | WARN | twin of case_304 differs in 'QuietComfort' vs '' but funds the same ads | solver pipeline; 1 allocation(s), unallocated 0 |
| case_611 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_612 | WARN | PASS | PASS | WARN | ad_197@scope_1371: conditional sign-off ad-limit_802 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_613 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_614 | WARN | PASS | PASS | WARN | ad_21@scope_1373: conditional sign-off ad-limit_680 funded without a compliance verdict; ad_23@scope_1373: conditional sign-off ad-limit_683 funded without a compliance verdict | solver pipeline; 2 allocation(s), unallocated 0 |
| case_617 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_618 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_619 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 80 |
| case_620 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 35 |
| case_621 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_622 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_624 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_625 | WARN | PASS | PASS | WARN | ad_75@scope_1375: conditional sign-off ad-limit_695 funded without a compliance verdict; question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_626 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_627 | WARN | PASS | PASS | WARN | ad_203@scope_1377: conditional sign-off ad-limit_838 funded without a compliance verdict | solver pipeline; 1 allocation(s), unallocated 0 |
| case_628 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 10 |
| case_629 | WARN | PASS | PASS | WARN | question asks about a test/comparison but comparisons_json is empty | solver pipeline; 1 allocation(s), unallocated 78 |
| case_631 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 2 allocation(s), unallocated 0 |
| case_632 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_634 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_635 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_638 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_639 | WARN | PASS | PASS | WARN | question asks about a creative detail but creative_recommendations_json is empty | solver pipeline; 1 allocation(s), unallocated 0 |
| case_640 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_641 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_642 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
| case_643 | PASS | PASS | PASS | PASS | All deterministic checks pass. | solver pipeline; 1 allocation(s), unallocated 0 |
