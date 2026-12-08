# Changelog

## [1.3.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.3.0-rc1...guppylang-internals-v1.3.0) (2026-12-07)


### ⚠ BREAKING CHANGES

* Detect linearity-violating array assignments at compile-time (#2652)

### Bug Fixes

* Generate unique function names during compilation (#2653)([10f2436](https://github.com/Quantinuum/guppylang/commit/10f24362f7253a732a518af02ca2948fcb0604ba))
* Detect linearity-violating array assignments at compile-time (#2652)([d8d001b](https://github.com/Quantinuum/guppylang/commit/d8d001b7eb12be302ec89d9960227a1c498efca9))
* Check unitary flags in protocols (#2651)([e23733c](https://github.com/Quantinuum/guppylang/commit/e23733c79b73ea3a4aec8ca23c86e19001473c66))
* Report invalid comptime use after an earlier compilation (#2650)([a4390da](https://github.com/Quantinuum/guppylang/commit/a4390da0b09c3c881441c5d0cbb9ef31a311364d))
* Support subscript access to structs at comptime (#2648)([6bb41b1](https://github.com/Quantinuum/guppylang/commit/6bb41b1f41d79c6c3bf130c0acf37e7bc1f1ff43))
* Provide cleaner error when calling a callable struct with the wrong number of arguments (#2605)([ddadcc6](https://github.com/Quantinuum/guppylang/commit/ddadcc6dd51b63efb6f7de0826222aa5e0c3be47))
* Restore outer custom call state after nested calls (#2606)([7f98c01](https://github.com/Quantinuum/guppylang/commit/7f98c0181e2ab052cd3533c989501e1c593aed8a))
* Error on subscripting frozenarray in comptime (#2601)([79f2cd2](https://github.com/Quantinuum/guppylang/commit/79f2cd21175a5a899d32eb18c1224e573a081653))
* Do not shorten comptime tuples when the type is shorter than the value (#2568)([2cbbccd](https://github.com/Quantinuum/guppylang/commit/2cbbccd4ab121595287d0c14e0ad197ec0dc7d3d))
* Reject using overloads as higher-order values during checking (#2534)([37e72dc](https://github.com/Quantinuum/guppylang/commit/37e72dcfbbf0423ec52bea72439d25d12d3e6555))
* Check nested modifier arguments in the enclosing unitary context (#2506)([aef9042](https://github.com/Quantinuum/guppylang/commit/aef90420cc4d4c5facf44dfdf6f075f36388a484))
* Freeze Python lists before passing them to Guppy (#2541)([d337326](https://github.com/Quantinuum/guppylang/commit/d33732677b26f7ce291147f48a08d7b80457b07c))
* @guppy.overload for struct dunder methods (#2439)([ba62d21](https://github.com/Quantinuum/guppylang/commit/ba62d217f3f3cbb7b0f369ae5c56a45e66800de8))
* Restrict `empty_array` to non-copyable types (#2527)([9a91a13](https://github.com/Quantinuum/guppylang/commit/9a91a13729c7c6d5632b790f8c4f7ce26130526c))
* Release custom call checker contexts after use (#2537)([ef5ee10](https://github.com/Quantinuum/guppylang/commit/ef5ee10a5f8057c9cdbca0979b3852a68c0481e4))
* Support combined callable modifier bounds (#2447)([290beb2](https://github.com/Quantinuum/guppylang/commit/290beb2a1cb6dd19bc29bc13f515c2116900ec91))


### Code Refactoring

* Make qubit finder exhaustive over type variants (#2507)([faafef7](https://github.com/Quantinuum/guppylang/commit/faafef7f1790fa44da9bb440ee874fce75db69e6))


### Features

* Explain which type parameter failed a Copy or Drop bound (#2599)([114134f](https://github.com/Quantinuum/guppylang/commit/114134faf102d5a02f30543fb88b9b1ae4bba28d))
* Add `global_phase` method (#2228)([768fbdd](https://github.com/Quantinuum/guppylang/commit/768fbdd3931ee00ab789b89174fe78c9a47d6a3e))
* Enable `power` modifier (#2550)([4cf704e](https://github.com/Quantinuum/guppylang/commit/4cf704e795d2ef9187a95ac8ebd9abe3fd6fdceb))
* Check protocols on struct (#2556)([efe6151](https://github.com/Quantinuum/guppylang/commit/efe61515f6852efaca18f30287d204203f045601))
* Treat types implementing `__call__` as `Callable` (#2549)([2a950bb](https://github.com/Quantinuum/guppylang/commit/2a950bbb9fe0806ae5ed25150254f4b284283a12))
* Add rich diagnostics for recursive type definitions (#2467)([3bf2558](https://github.com/Quantinuum/guppylang/commit/3bf255894378515ec2d35e9692a102f29198d2b1))


### Performance Improvements

* Avoid generating redundant order edges where a weak effect is subsumed by its strong counterpart (#2590)([5729d36](https://github.com/Quantinuum/guppylang/commit/5729d36656bcfe5a7362be246bdb56ee92c502d2))
* Select required CFG predecessor outputs for successors through basic blocks instead of conditionals (#2311)([57ef780](https://github.com/Quantinuum/guppylang/commit/57ef78030cb85686b923258ee654efc70bda2b6e))

## [1.3.0-rc1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.3.0-rc0...guppylang-internals-v1.3.0-rc1) (2026-12-04)


### ⚠ BREAKING CHANGES

* Detect linearity-violating array assignments at compile-time (#2652)


### Bug Fixes

* Generate unique function names during compilation (#2653)([10f2436](https://github.com/Quantinuum/guppylang/commit/10f24362f7253a732a518af02ca2948fcb0604ba))
* Detect linearity-violating array assignments at compile-time (#2652)([d8d001b](https://github.com/Quantinuum/guppylang/commit/d8d001b7eb12be302ec89d9960227a1c498efca9))
* Check unitary flags in protocols (#2651)([e23733c](https://github.com/Quantinuum/guppylang/commit/e23733c79b73ea3a4aec8ca23c86e19001473c66))
* Report invalid comptime use after an earlier compilation (#2650)([a4390da](https://github.com/Quantinuum/guppylang/commit/a4390da0b09c3c881441c5d0cbb9ef31a311364d))
* Support subscript access to structs at comptime (#2648)([6bb41b1](https://github.com/Quantinuum/guppylang/commit/6bb41b1f41d79c6c3bf130c0acf37e7bc1f1ff43))

## [1.3.0-rc0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.4...guppylang-internals-v1.3.0-rc0) (2026-11-30)


### Bug Fixes

* Provide cleaner error when calling a callable struct with the wrong number of arguments (#2605)([ddadcc6](https://github.com/Quantinuum/guppylang/commit/ddadcc6dd51b63efb6f7de0826222aa5e0c3be47))
* Restore outer custom call state after nested calls (#2606)([7f98c01](https://github.com/Quantinuum/guppylang/commit/7f98c0181e2ab052cd3533c989501e1c593aed8a))
* Error on subscripting frozenarray in comptime (#2601)([79f2cd2](https://github.com/Quantinuum/guppylang/commit/79f2cd21175a5a899d32eb18c1224e573a081653))
* Do not shorten comptime tuples when the type is shorter than the value (#2568)([2cbbccd](https://github.com/Quantinuum/guppylang/commit/2cbbccd4ab121595287d0c14e0ad197ec0dc7d3d))
* Reject using overloads as higher-order values during checking (#2534)([37e72dc](https://github.com/Quantinuum/guppylang/commit/37e72dcfbbf0423ec52bea72439d25d12d3e6555))
* Check nested modifier arguments in the enclosing unitary context (#2506)([aef9042](https://github.com/Quantinuum/guppylang/commit/aef90420cc4d4c5facf44dfdf6f075f36388a484))
* Freeze Python lists before passing them to Guppy (#2541)([d337326](https://github.com/Quantinuum/guppylang/commit/d33732677b26f7ce291147f48a08d7b80457b07c))
* @guppy.overload for struct dunder methods (#2439)([ba62d21](https://github.com/Quantinuum/guppylang/commit/ba62d217f3f3cbb7b0f369ae5c56a45e66800de8))
* Restrict `empty_array` to non-copyable types (#2527)([9a91a13](https://github.com/Quantinuum/guppylang/commit/9a91a13729c7c6d5632b790f8c4f7ce26130526c))
* Release custom call checker contexts after use (#2537)([ef5ee10](https://github.com/Quantinuum/guppylang/commit/ef5ee10a5f8057c9cdbca0979b3852a68c0481e4))
* Support combined callable modifier bounds (#2447)([290beb2](https://github.com/Quantinuum/guppylang/commit/290beb2a1cb6dd19bc29bc13f515c2116900ec91))


### Code Refactoring

* Make qubit finder exhaustive over type variants (#2507)([faafef7](https://github.com/Quantinuum/guppylang/commit/faafef7f1790fa44da9bb440ee874fce75db69e6))


### Features

* Explain which type parameter failed a Copy or Drop bound (#2599)([114134f](https://github.com/Quantinuum/guppylang/commit/114134faf102d5a02f30543fb88b9b1ae4bba28d))
* Add `global_phase` method (#2228)([768fbdd](https://github.com/Quantinuum/guppylang/commit/768fbdd3931ee00ab789b89174fe78c9a47d6a3e))
* Enable `power` modifier (#2550)([4cf704e](https://github.com/Quantinuum/guppylang/commit/4cf704e795d2ef9187a95ac8ebd9abe3fd6fdceb))
* Check protocols on struct (#2556)([efe6151](https://github.com/Quantinuum/guppylang/commit/efe61515f6852efaca18f30287d204203f045601))
* Treat types implementing `__call__` as `Callable` (#2549)([2a950bb](https://github.com/Quantinuum/guppylang/commit/2a950bbb9fe0806ae5ed25150254f4b284283a12))
* Add rich diagnostics for recursive type definitions (#2467)([3bf2558](https://github.com/Quantinuum/guppylang/commit/3bf255894378515ec2d35e9692a102f29198d2b1))


### Performance Improvements

* Avoid generating redundant order edges where a weak effect is subsumed by its strong counterpart (#2590)([5729d36](https://github.com/Quantinuum/guppylang/commit/5729d36656bcfe5a7362be246bdb56ee92c502d2))
* Select required CFG predecessor outputs for successors through basic blocks instead of conditionals (#2311)([57ef780](https://github.com/Quantinuum/guppylang/commit/57ef78030cb85686b923258ee654efc70bda2b6e))

## [1.2.5](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.4...guppylang-internals-v1.2.5) (2026-12-03)


### Bug Fixes

* Overload resolution involving structs in comptime (#2621)([1de704c](https://github.com/Quantinuum/guppylang/commit/1de704c6298f4fc6c6e939817281c76cf5187e34))

## [1.2.4](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.3...guppylang-internals-v1.2.4) (2026-11-30)


### Bug Fixes

* Prohibit require in structs and declare in protocols (#2602)([37d5bf1](https://github.com/Quantinuum/guppylang/commit/37d5bf12b13db89498f21e02a5d0e20f8d348959))
* Coerce values from explicit comptime expressions (#2596)([f7473ce](https://github.com/Quantinuum/guppylang/commit/f7473ce8f48fb5cb488e5b45eefe45fb0eef03a2))
* Respect user provided link name on comptime functions (#2593)([9b266fd](https://github.com/Quantinuum/guppylang/commit/9b266fd50bf70a9e6b3d3f5b601114223b5485bd))
* Compile and lower comptime functions with fully qualified names (#2592)([cff4ab1](https://github.com/Quantinuum/guppylang/commit/cff4ab1c77281eabeaab8b7e9af730451b1b0b29))

## [1.2.3](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.2...guppylang-internals-v1.2.3) (2026-11-26)


### Bug Fixes

* Use the unwrapped function for source-file lookup (#2585)([529da1b](https://github.com/Quantinuum/guppylang/commit/529da1bc2b87b9f4d8502ec20320ef8b6cfb9a03))
* Add order edges for panic effects to all array accesses (#2584)([5865766](https://github.com/Quantinuum/guppylang/commit/58657660c9c4345a9d71c0ab244d1f88500bbe0a))
* Coerce values assigned to struct fields (#2580)([a314f19](https://github.com/Quantinuum/guppylang/commit/a314f19d891ae65eccd7cf1adc5996a8c3d113df))

## [1.2.2](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.1...guppylang-internals-v1.2.2) (2026-11-19)


### Bug Fixes

* Ensure that call graph is not overwritten during checking (#2559)([ed85d0a](https://github.com/Quantinuum/guppylang/commit/ed85d0a667af41acfd09fdcf24c2252a725aee1b))

## [1.2.1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.0...guppylang-internals-v1.2.1) (2026-11-11)


### Bug Fixes

* Raise minimum `tket` version to 0.15.15 (#2526)([cf2336b](https://github.com/Quantinuum/guppylang/commit/cf2336b3a69ccfedac1a5065fe7e70b722307e4e))
* Ignore docstrings in guppy.unitary classes (#2524)([425437c](https://github.com/Quantinuum/guppylang/commit/425437caeb8856da12e33c982f624ebbc536d066))
* Reject whole-value uses of mixed quantum/classical structs and tuples under dagger (#2523)([02544e0](https://github.com/Quantinuum/guppylang/commit/02544e0496732e4b5ef404cb699aa8e5879dd046))
* Fix linearity checking of struct and tuple fields in control blocks (#2510)([d4870c4](https://github.com/Quantinuum/guppylang/commit/d4870c4b6f371fc523f6690a6bc9b1e3a3b83ec8))
* Detect qubits in struct and enum fields when checking control constraints (#2509)([74ea66a](https://github.com/Quantinuum/guppylang/commit/74ea66a9038eb3f4d6611b9a276f8f43b2fe5f35))

## [1.2.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.2.0-rc0...guppylang-internals-v1.2.0) (2026-10-26)


### Bug Fixes

* Avoid retaining the entire call stack when storing frames for compilation stage (#2458)([7aa5f25](https://github.com/Quantinuum/guppylang/commit/7aa5f25a643605abaa1ca8f8e2470069a09375e0))


### Features

* Add loading edges in the callgraph (#2448)([b2d07cf](https://github.com/Quantinuum/guppylang/commit/b2d07cf83a299fa03f677bc3ba2163fe80545bbf))

## [1.2.0-rc0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1.3...guppylang-internals-v1.2.0-rc0) (2026-10-21)


### Bug Fixes

* Bump tket dependency to 0.15.12 (#2440)([c430b05](https://github.com/Quantinuum/guppylang/commit/c430b058250cab6bbcf21158ee91d08463e48aea))
* Effects in ext_module_decorator and for from_halfturns_unchecked (#2438)([4f85c47](https://github.com/Quantinuum/guppylang/commit/4f85c477083af1059826c24ff5fa352a749e442d))
* Remove unsound effect defaults from hugr_op and custom_func and add many missing effects (#2269)([df85c2d](https://github.com/Quantinuum/guppylang/commit/df85c2d632a366a7eb39cf75e65c8eb23985133c))
* Resolve calls to nested functions iff capturing closures are disabled (#2279)([c386494](https://github.com/Quantinuum/guppylang/commit/c386494714b9963ce57219cb4e6cfe932792af19))


### Documentation

* Use Oxford spelling consistently in public documentation (#2341)([b04bcd2](https://github.com/Quantinuum/guppylang/commit/b04bcd241003adb6b5ef79a6af68e48bcddcff0c))


### Features

* Split effects into ALLOC, FREE, OUTPUT, PANIC, RNG and impose weak and strong ordering (#2363)([609cb6f](https://github.com/Quantinuum/guppylang/commit/609cb6f2b3fefa30f3292b277f362365256a8b76))
* Type-level arithmetic (#2418)([c7d5e11](https://github.com/Quantinuum/guppylang/commit/c7d5e11a3ef02ce4b7e9f293e989da52660e99e6))
* Preserve barriers and static array outputs in comptime (#2263)([6727a99](https://github.com/Quantinuum/guppylang/commit/6727a99c7dc5ba8b07e638534340b0fef947a192))
* Guppy standard math module using HUGR math extension (#2365)([6781ffd](https://github.com/Quantinuum/guppylang/commit/6781ffd0aa414ba2b1f483d247f5d485d112aa90))
* Custom modifiers as struct and enum methods (#2277)([28ee857](https://github.com/Quantinuum/guppylang/commit/28ee8574947847e32c59f4f45872f295df6f1aaa))


### Performance Improvements

* Avoid single dispatch on hot code paths (#2317)([7d5589e](https://github.com/Quantinuum/guppylang/commit/7d5589ee9b6938a7c64bfdd25690ff365cde746d))

## [1.1.5](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1.4...guppylang-internals-v1.1.5) (2026-10-26)


### Bug Fixes

* Avoid retaining the entire call stack when storing frames for compilation stage (#2457)([fc979f3](https://github.com/Quantinuum/guppylang/commit/fc979f37bdf3fa174582f97ac99330ff17d42f71))

## [1.1.4](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1.3...guppylang-internals-v1.1.4) (2026-10-22)


### Features

* Add loading edges in the callgraph (#2450)([9b53a42](https://github.com/Quantinuum/guppylang/commit/9b53a420fdaed6f2983dcc8189b3003e4a66f215))

## [1.1.3](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1.2...guppylang-internals-v1.1.3) (2026-10-07)


### Bug Fixes

* Infer type variables in higher order generic modifier arguments (#2402)([4f3ec86](https://github.com/Quantinuum/guppylang/commit/4f3ec86a70404a3c517d75e110a1af8f247110e9))
* Resolve instance methods from generic protocol bounds (#2401)([602f1bd](https://github.com/Quantinuum/guppylang/commit/602f1bd6f2555cf594f46891bba18526e3d46984))
* Resolve enclosing-scope names in `@guppy.unitary` methods (#2389)([cbcd28c](https://github.com/Quantinuum/guppylang/commit/cbcd28c7972f3dc24f44061998371ba4b7b67834))

## [1.1.2](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1.1...guppylang-internals-v1.1.2) (2026-09-29)


### Bug Fixes

* Bad span for missing return diagnostic with walrus loop condition (#2380)([da8668b](https://github.com/Quantinuum/guppylang/commit/da8668bf253f7afa8362ddc5277e306a8215897f))
* Clear stale inout flags on copyable generic captures (#2379)([fd78419](https://github.com/Quantinuum/guppylang/commit/fd784190b21da37003183a506a1acec99a4463c4))
* Local variables being shadowed by global definitions (#2378)([d253322](https://github.com/Quantinuum/guppylang/commit/d253322bd9d0c4b896ebd84944a7312eee6971f1))

## [1.1.1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1.0-rc0...guppylang-internals-v1.1.1) (2026-09-14)


### Bug Fixes

* Controlled implementation signature check is not more order-sensitive (#2326)([997c555](https://github.com/Quantinuum/guppylang/commit/997c555692b4c420e2caaa6e0fa29d01c22bda07))
* Reject unsupported statements in `@guppy.unitary` classes (#2312)([7d91c17](https://github.com/Quantinuum/guppylang/commit/7d91c17243becdc914e5d68da2b9b5325386ed66))


## [1.1.0-rc0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.4...guppylang-internals-v1.1.0-rc0) (2026-09-09)


### Bug Fixes

* Add correct location debug info to calls inside comptime functions (#2229)([4bfd142](https://github.com/Quantinuum/guppylang/commit/4bfd142e9851c39b0dbfe8ae84ed2906b495fed2))
* Check+trace more functions before compilation starts (#2210)([f98a63c](https://github.com/Quantinuum/guppylang/commit/f98a63c9608e70a8a2dcc291b4e75608fc7e56b5))
* Unsupported inheritance error for guppy-defined bases (#2211)([5fb7ce4](https://github.com/Quantinuum/guppylang/commit/5fb7ce4610e8c7aed8595332b3e35f01f42f7ef6))
* Add debug info to nested function definitions (#2112)([2bca2da](https://github.com/Quantinuum/guppylang/commit/2bca2da08625dd0b92ea293fcf058454c49bec9c))
* Don't emit coercion hint for temporary variables (#2025)([75ed748](https://github.com/Quantinuum/guppylang/commit/75ed748103d984f9f756567161bf43121fc3c02c))


### Code Refactoring

* Enforce barrier between checking and compilation stages (#2224)([a018d8c](https://github.com/Quantinuum/guppylang/commit/a018d8c1caa84c15709ce9a5d8a46bf0a81fb330))
* Extract stringifiers for internal definitions (#2243)([805644d](https://github.com/Quantinuum/guppylang/commit/805644d3005bb55029514a415e8227f52974ff97))
* Update codebase to python 3.12 (#1991)([d6ef163](https://github.com/Quantinuum/guppylang/commit/d6ef16382b5f18a2dc867b35f9747e3c0ef8bd56))
* Split unification of consts into a separate function (#2219)([0606a79](https://github.com/Quantinuum/guppylang/commit/0606a7989b7ccdf27e78302a8b6cdd06f9c30509))
* Reduce verbosity of unitary checker (#2223)([c7692f9](https://github.com/Quantinuum/guppylang/commit/c7692f9c26fa27e41aed8c80da9267356c023167))
* Remove redundant checks for function type unitary flags (#2203)([4f47823](https://github.com/Quantinuum/guppylang/commit/4f478235a7fef29b20de60c38767a0990d46321e))
* Do tracing during checking (#2104)([28fffa6](https://github.com/Quantinuum/guppylang/commit/28fffa6b22516d7afa3b3c10075f372b1183d122))
* Remove EXTENSION_OPS_WITH_SIDE_EFFECTS, pass effects alongside DataflowOp (#2024)([47205e9](https://github.com/Quantinuum/guppylang/commit/47205e950e86cce0acd73a9f57a85a46df3a4078))
* Remove inheritance of CompiledCallableDef from CallableDef (#2037)([c8fa3b4](https://github.com/Quantinuum/guppylang/commit/c8fa3b436a002962b037e122105a6420feb05939))
* Remove ProtocolCall (#2034)([218651f](https://github.com/Quantinuum/guppylang/commit/218651f0e33ab9dc0e742fb80155ef3ef0c0821d))


### Features

* Compilation for custom modifier implementations (#2274)([79478f3](https://github.com/Quantinuum/guppylang/commit/79478f3ec31e02d3b957942d837b501c79f92d1f))
* Support static methods on types (#1699)([702bcb0](https://github.com/Quantinuum/guppylang/commit/702bcb09d2aae7c918c0311c6ff4bc5ed6abdb45))
* Analyse call graph and use it to infer effects to reduce order edges (#2035)([58b8e28](https://github.com/Quantinuum/guppylang/commit/58b8e2897b3a3fc56c94c52716c5a4e8144c15a8))
* Checking custom modifiers (#2192)([b96b18f](https://github.com/Quantinuum/guppylang/commit/b96b18fea772671f1d89747369e0ed25e9cd2920))
* Better Error when calling method on Struct class   (#2093)([ed54651](https://github.com/Quantinuum/guppylang/commit/ed546512c15995f0b6011652f893b70cbc935d3a))
* Add @inline decorator (#1976)([0f79ee4](https://github.com/Quantinuum/guppylang/commit/0f79ee49fa367a2991b3dfa6c30dcf2a35a28dfa))
* Add better error message for distinct nested functions. (#2208)([2c32ca6](https://github.com/Quantinuum/guppylang/commit/2c32ca67e819b48cfad2da0cf046dbaf519129fd))
* Support for GPU modules (#1854)([df1bd0c](https://github.com/Quantinuum/guppylang/commit/df1bd0c06efb07dd42869dcca790d881b2f61c3b))
* Add error message for missing self args (#2188)([08de37a](https://github.com/Quantinuum/guppylang/commit/08de37adec3e0a2df14da599aadce2df8efe3c84))
* Add target platform configuration for optimizer and emulator (#2180)([20a7af6](https://github.com/Quantinuum/guppylang/commit/20a7af6def72f047977d8af2f70eb462e5ad34f2))
* Add optional `debug_mode` argument to `compile` and `emulator` (#2126)([bb886d2](https://github.com/Quantinuum/guppylang/commit/bb886d296922ac878c73b98a9f884ac3a54ca575))
* Add quantum pass to default opt level (#2063)([2970cb5](https://github.com/Quantinuum/guppylang/commit/2970cb5ce9445896c12e3cbc84d76368dd7f4d7d))


## [1.0.4](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.3...guppylang-internals-v1.0.4) (2026-09-08)


### Performance Improvements

* Upgrade hugr to v0.18.6, tket to v0.15.8, qis-compiler to v0.4.3 (#2289)([0345e72](https://github.com/Quantinuum/guppylang/commit/0345e729fb0b945be50ee0a4dc9e1b17ce05b4a1))

## [1.0.3](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.2...guppylang-internals-v1.0.3) (2026-09-01)


### Bug Fixes

* Raise minimum version of tket to 0.15.7 (#2266)([3733050](https://github.com/Quantinuum/guppylang/commit/3733050b9c6a0d16e4536ebfd068977d92f66524))

## [1.0.2](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.1...guppylang-internals-v1.0.2) (2026-08-27)


### Bug Fixes

* Prevent mutation of projections of moved values (#2241)([aeb8598](https://github.com/Quantinuum/guppylang/commit/aeb8598df206fcedf4e0582b6eeeb4cc854cf59d))
* Internal error in generating function span for missing return annotation error on nested functions (#2222)([f7e3648](https://github.com/Quantinuum/guppylang/commit/f7e36483b98d94f0de7f726da48bf20a71c58c06))

## [1.0.1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.36.1...guppylang-internals-v1.0.1) (2026-08-03)


### ⚠ BREAKING CHANGES

* Stop treating protocol bounds as always copyable and droppable (#2142)
* Type args to Either/Result factory methods `right`/`err` are now the same way round (#2139)


### Bug Fixes

* (Don't) Handle kwargs in dummy decorator  (#2156)([6213723](https://github.com/Quantinuum/guppylang/commit/62137233b4769ebddca879fa1239a6293f1099e5))
* Make most builtin functions + struct constructors daggerable (#2151)([e7fbacb](https://github.com/Quantinuum/guppylang/commit/e7fbacb77aebd3f7fdc3276748caa77bf6602e9d))
* Assign a `FunctionDefType` to nested functions (#2116) (#2147)([b38ab14](https://github.com/Quantinuum/guppylang/commit/b38ab14234fced20603e557cdcc1150edca0f9e2))
* Preserve generic parameters in modifier blocks  (#2146)([cfa9b98](https://github.com/Quantinuum/guppylang/commit/cfa9b98f8318f340cdaca42bd5193e91d9580b3c))
* Address missing API docs members from the std.collections module (#2145)([ef7fed9](https://github.com/Quantinuum/guppylang/commit/ef7fed93ed30e484878ffea486ff69d7e6a9d6e4))
* Correctly parse modifier protocol bounds  (#2144)([c49798b](https://github.com/Quantinuum/guppylang/commit/c49798b9cfaeca7e61010f5a82f47457687c4d10))
* Stop treating protocol bounds as always copyable and droppable (#2142)([6f4fbab](https://github.com/Quantinuum/guppylang/commit/6f4fbab85106f73132c8cad72ff1cb6975f0cb3e))
* Type args to Either/Result factory methods `right`/`err` same way round (#2139)([09f6baf](https://github.com/Quantinuum/guppylang/commit/09f6bafe3d1ca8e77ea33cd583a7c3455ab7c042))
* False type error when checking `Callable` protocol  (#2138)([e719ceb](https://github.com/Quantinuum/guppylang/commit/e719cebf1898157c764c8ecf35ba0383cf3cc3bc))
* Correctly derive linearity of structs from their fields  (#2135)([ccd42a9](https://github.com/Quantinuum/guppylang/commit/ccd42a957a41890e2000cfea107c9e8ec721cfd4))
* Fix comptime inout updates for `state_output` (and other custom) functions (#2132)([4fbd07a](https://github.com/Quantinuum/guppylang/commit/4fbd07a47a3274a841ad29df30c9fe369d7a6a9f))
* Unitary checker skips invalid function calls in arguments (#2131)([524a11c](https://github.com/Quantinuum/guppylang/commit/524a11c734d812bb3503c6e84b715dca3f65f3d6))


### Code Refactoring

* Remove version guards for Python 3.12 lower bound (#2141)([04f3b26](https://github.com/Quantinuum/guppylang/commit/04f3b2660db2a4561672acdc3790219082d8dc00))


### Features

* Add RemoveRedundancies pass to default compilation (#2148)([8f29b43](https://github.com/Quantinuum/guppylang/commit/8f29b43a714f87879ed841bd4d34de244bc6eff7))
* Smarter coercions in array constructor (#2134)([5342e74](https://github.com/Quantinuum/guppylang/commit/5342e74992161c71dfe17bf7cb3e298411d26633))

## [1.0.0-rc2](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-rc1...guppylang-internals-v1.0.0-rc2) (2026-07-17)


### ⚠ BREAKING CHANGES

* Raise an error if non daggerable classical functions are used in dagger cotext (#2066)


### Bug Fixes

* Disallow Callable as return type (#2054)([d531d95](https://github.com/Quantinuum/guppylang/commit/d531d95faadfcd407830c78dc0fb4ce5e4497bbd))


### Code Refactoring

* Remove deprecated qsystem extension usage (#2032)([91e1254](https://github.com/Quantinuum/guppylang/commit/91e125475d0de3d0be953cfc65a90605d6c8804f))


### Features

* Update hugr to `0.18.2`, implement value ext resolution (#2064)([a3e80a5](https://github.com/Quantinuum/guppylang/commit/a3e80a5b0245b89eae10bda3170d6a7011a30344))
* Raise an error if non daggerable classical functions are used in dagger cotext (#2066)([61044cb](https://github.com/Quantinuum/guppylang/commit/61044cb9d55e0e2c82b51b0abd44682dc0d6b5df))
* Emit hint when branch type mismatch can be fixed via coercions (#2055)([86d5814](https://github.com/Quantinuum/guppylang/commit/86d5814af5aad411100acd8405d59b697bf8b90c))

## [1.0.0-rc1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-rc0...guppylang-internals-v1.0.0-rc1) (2026-07-07)


### ⚠ BREAKING CHANGES

* Remove dagger flags cancellation inside `daggerable` functions (#2020)


### Bug Fixes

* Remove dagger flags cancellation inside `daggerable` functions (#2020)([e515ab5](https://github.com/Quantinuum/guppylang/commit/e515ab5c45356185d8c8c4002aaa7033783622bb))
* Make auto type params for protocol bounds unique (#2012)([b2c4e96](https://github.com/Quantinuum/guppylang/commit/b2c4e96275a4b8f576802752ee3ac1ddd50a2772))

## [1.0.0-rc0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a8...guppylang-internals-v1.0.0-rc0) (2026-07-02)


### ⚠ BREAKING CHANGES

* Drop support for Python 3.10 and 3.11 (#1985)


### Bug Fixes

* Fix inout updates for overloaded functions in a comptime context (#1986)([100f1b9](https://github.com/Quantinuum/guppylang/commit/100f1b9bbf5a863bf94353d14fc6ec07f110d791))
* Assumption check for ModifiableFunctionProtocol (#1974)([2cd0459](https://github.com/Quantinuum/guppylang/commit/2cd04591b3033c0e9b44c81e9e395139a3be6d84))


### Features

* Drop support for Python 3.10 and 3.11 (#1985)([9e3e543](https://github.com/Quantinuum/guppylang/commit/9e3e54395c791ea4c869ba995bbb0f175643b92f))
* Choose a valid protocol when multiple protocols give a method (#1945)([272c1de](https://github.com/Quantinuum/guppylang/commit/272c1de729da36ffaab49724682070767f9f5e2b))
* Disallow protocols as return types (#1967)([18ae480](https://github.com/Quantinuum/guppylang/commit/18ae48007179cedf2445b67508b3fd60a2c7b738))

## [1.0.0-a8](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.1...guppylang-internals-v1.0.0-a8) (2026-06-30)


### ⚠ BREAKING CHANGES

* Turn modifiers into protocols (#1951)
* Add `@expected_qubits` decorator and remove `max_qubits` kwarg (#1942)
* Bump `hugr` and `tket` dependencies to 0.18 and 0.15 resp. (#1963)
* Better error for Protocols as types in struct fields (#1952)
* Implicit loading of Python values (#1944)
* Add function item type (#1950)
* Make modifier block names stable under repeated compilations (#1907)
* Add `Callable` protocol (#1929)
* Add `@metadata` decorator (#1937)


### Bug Fixes

* Improve precision on span of missing return type error to function header (#1882)([4b7260b](https://github.com/Quantinuum/guppylang/commit/4b7260b10a4128fcd7473a0421beb15fa9a127b8))
* Allow 'frozen' kwarg in _DummyGuppy mock class (#1946)([3a0f2cc](https://github.com/Quantinuum/guppylang/commit/3a0f2cc431006639022797f35a18fcf8b67f7ec9))
* Make modifier block names stable under repeated compilations (#1907)([975105e](https://github.com/Quantinuum/guppylang/commit/975105ec691160a8fc0e12ca52e07004613f8308))
* Improve error message for struct type application in comptime (#1938)([9a1c1d3](https://github.com/Quantinuum/guppylang/commit/9a1c1d31f5a00a0f628e0d9b7ede2055eac21102))


### Features

* Point users of native Python lists experimental feature to array via helptext (#1965)([df20e05](https://github.com/Quantinuum/guppylang/commit/df20e0597db46842f2fadd55ff8553abef03c8f3))
* Turn modifiers into protocols (#1951)([8cbe5fd](https://github.com/Quantinuum/guppylang/commit/8cbe5fd3673e1605b599994a5341aadf3bbba816))
* Add `@expected_qubits` decorator and remove `max_qubits` kwarg (#1942)([a50e5fb](https://github.com/Quantinuum/guppylang/commit/a50e5fb8f6a347a17425738ceeb6e1101a7c47cc))
* Bump `hugr` and `tket` dependencies to 0.18 and 0.15 resp. (#1963)([bb90943](https://github.com/Quantinuum/guppylang/commit/bb9094333158b52f717acf7a24c998e389e59756))
* Better error for Protocols as types in struct fields (#1952)([636c74e](https://github.com/Quantinuum/guppylang/commit/636c74e4a310f16aa73b580fff08e304853f33bd))
* Add hint to error when passing `Measurement` values to `output` (#1955)([85d3b94](https://github.com/Quantinuum/guppylang/commit/85d3b944782946580814d873eb2653a71cb03d2b))
* Implicit loading of Python values (#1944)([1a5a1e4](https://github.com/Quantinuum/guppylang/commit/1a5a1e46ea1f62dc33871fb98eb62ce0c3d09d3c))
* Add function item type (#1950)([503063c](https://github.com/Quantinuum/guppylang/commit/503063cd1341ce26665f84da8e3f2bbfea8cf261))
* Add `Callable` protocol (#1929)([5231e39](https://github.com/Quantinuum/guppylang/commit/5231e3976394ba1ec12655612a8f5d217a5c018f))
* Add `@metadata` decorator (#1937)([206d309](https://github.com/Quantinuum/guppylang/commit/206d309b01798ea9cb3feae37bc03aa94efb88bb))

## [1.1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0...guppylang-internals-v1.1) (2026-06-25)

Note that this release raises the minimum compatible version of `pytket` to `2.7.0`.

### ⚠ BREAKING CHANGES

* Infer unitary flags when loading `pytket` circuits (#1897)
* Mark unitary callable interfaces as experimental (#1927)


### Bug Fixes

* Mark unitary callable interfaces as experimental (#1927)([ac12917](https://github.com/Quantinuum/guppylang/commit/ac1291792704e53b0a6dfdac9b94fd2dac4389e3))


### Code Refactoring

* Move libraries into their own module (#1930)([dd5ca00](https://github.com/Quantinuum/guppylang/commit/dd5ca00a6a911ec54c3f3a5bc1b7c92ad665a84a))


### Features

* Render diagnostics when stringifying `GuppyError` (#1936)([9d3d36f](https://github.com/Quantinuum/guppylang/commit/9d3d36f6e600591def66358d117688593d58f9de))
* Infer unitary flags when loading `pytket` circuits (#1897)([0b57ad9](https://github.com/Quantinuum/guppylang/commit/0b57ad9e8e36e336c4b75cc653aff1afdafad602))

## [1.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a5...guppylang-internals-v1.0) (2026-06-24)


### ⚠ BREAKING CHANGES

* Add type aliases (#1645)
* Promote `control` and `dagger` modifiers from experimental (#1881)
* Remove deprecated decorators, functions, and sync dummy interface (#1855)
* Allow implicit self args in protocols (#1770)
* Rename result and state_result to output and state_output (#1871)


### Bug Fixes

* Add fallthrough error location (#1919)([00de27c](https://github.com/Quantinuum/guppylang/commit/00de27c3bd41fce1188e87dcfb1e6c2c541d37ee))
* Disable imprecise array indexing check (#1859)([9f2afe0](https://github.com/Quantinuum/guppylang/commit/9f2afe045e886869bfa6789f2e7ed0a064e12e10))


### Code Refactoring

* Remove deprecated reexports and leave custom import errors (#1886)([3c19192](https://github.com/Quantinuum/guppylang/commit/3c1919266b82e039017394f23bccf9381fda5a6b))
* Remove deprecated decorators, functions, and sync dummy interface (#1855)([68b217c](https://github.com/Quantinuum/guppylang/commit/68b217c92350b3e3ebe40779b7d97e0955f945f9))
* Rename result and state_result to output and state_output (#1871)([a6a6ff6](https://github.com/Quantinuum/guppylang/commit/a6a6ff6ce3220fec258b22cb412cb8314d661302))


### Features

* Add type aliases (#1645)([5a3554a](https://github.com/Quantinuum/guppylang/commit/5a3554a649a8b1c3a45d8818d5f28c845f7758bf))
* Better error message for protocol method signature mismatch (#1904)([80be9fc](https://github.com/Quantinuum/guppylang/commit/80be9fcccfd7b78b121616020de18a19c02d22cb))
* Promote `control` and `dagger` modifiers from experimental (#1881)([7eb1d5c](https://github.com/Quantinuum/guppylang/commit/7eb1d5c8ef34ae8ed7551523d3c16a58aadf0bca))
* Allow implicit self args in protocols (#1770)([cecc955](https://github.com/Quantinuum/guppylang/commit/cecc955a50c00fc8fc3c770e7ccbfb932d845b5b))


### Performance Improvements

* More efficient calling frame detection (#1884)([487a8ac](https://github.com/Quantinuum/guppylang/commit/487a8ac51068cec688d3794fcd59848896157a34))

## [1.0.0-a5](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a4...guppylang-internals-v1.0.0-a5) (2026-06-15)


### ⚠ BREAKING CHANGES

* Split internal decorators into modules and unify calling frame detection ([#1853](https://github.com/Quantinuum/guppylang/issues/1853))
* Protocol checking ([#1765](https://github.com/Quantinuum/guppylang/issues/1765))
* Support generic comptime functions ([#1630](https://github.com/Quantinuum/guppylang/issues/1630))

### Features

* Allow protocol type args to be referenced in methods ([#1769](https://github.com/Quantinuum/guppylang/issues/1769)) ([cb9bc3e](https://github.com/Quantinuum/guppylang/commit/cb9bc3e32c1c3f9995d235ff3470a2580b03be24))
* Protocol checking ([#1765](https://github.com/Quantinuum/guppylang/issues/1765)) ([6c67f07](https://github.com/Quantinuum/guppylang/commit/6c67f071e336cc81d295cb03db7b8e52e1b7cd01))
* Split qsystem into helios and sol modules ([#1848](https://github.com/Quantinuum/guppylang/issues/1848)) ([1c86e43](https://github.com/Quantinuum/guppylang/commit/1c86e43b71e703ec73f3560f0fdfec172704cc2e))
* Support generic comptime functions ([#1630](https://github.com/Quantinuum/guppylang/issues/1630)) ([36a708c](https://github.com/Quantinuum/guppylang/commit/36a708cf7cf015ff72543bd009933b82797163a2))


### Bug Fixes

* Use correct key for unitary flag metadata ([#1844](https://github.com/Quantinuum/guppylang/issues/1844)) ([4638bc1](https://github.com/Quantinuum/guppylang/commit/4638bc113b634dea1a04e30c08df162700b07bca))


### Code Refactoring

* Split internal decorators into modules and unify calling frame detection ([#1853](https://github.com/Quantinuum/guppylang/issues/1853)) ([5e1187e](https://github.com/Quantinuum/guppylang/commit/5e1187eccf02000d23e2cb8abecdd6f6f7edb5ac))

## [1.0.0-a4](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a3...guppylang-internals-v1.0.0-a4) (2026-06-12)


### ⚠ BREAKING CHANGES

* Change the return type of measurement functions to a new `Measurement` type and remove opaque bools from the compiler ([#1707](https://github.com/Quantinuum/guppylang/issues/1707))
* Replace track_hugr_side_effects monkeypatch with hierarchy of builder classes ([#1829](https://github.com/Quantinuum/guppylang/issues/1829))

### Features

* Change the return type of measurement functions to a new `Measurement` type and remove opaque bools from the compiler ([#1707](https://github.com/Quantinuum/guppylang/issues/1707)) ([9460e6b](https://github.com/Quantinuum/guppylang/commit/9460e6b672fe84d87f360b7d521b6b9d5b736da2))


### Code Refactoring

* Replace track_hugr_side_effects monkeypatch with hierarchy of builder classes ([#1829](https://github.com/Quantinuum/guppylang/issues/1829)) ([5b6e4a2](https://github.com/Quantinuum/guppylang/commit/5b6e4a2ac2642ff66fa8ea091273c8d978189f6c))

## [1.0.0-a3](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a2...guppylang-internals-v1.0.0-a3) (2026-06-10)


### ⚠ BREAKING CHANGES

* Remove `power` flags and rename flag `dagger` to `daggerable` and `control` to `controllable` ([#1838](https://github.com/Quantinuum/guppylang/issues/1838))
* Remove vacuous pytket extra from distributions ([#1836](https://github.com/Quantinuum/guppylang/issues/1836))
* Experimental features should only be enabled globally ([#1825](https://github.com/Quantinuum/guppylang/issues/1825))
* Error handling for outside use of variables scoped to modifier blocks ([#1712](https://github.com/Quantinuum/guppylang/issues/1712))

### Features

* Error handling for outside use of variables scoped to modifier blocks ([#1712](https://github.com/Quantinuum/guppylang/issues/1712)) ([cab8077](https://github.com/Quantinuum/guppylang/commit/cab8077732493ce120a8656b970af182e708bfac))


### Bug Fixes

* Allow check on generic functions that do not require monomorphisation ([#1666](https://github.com/Quantinuum/guppylang/issues/1666)) ([126124b](https://github.com/Quantinuum/guppylang/commit/126124bfdc8a566cc84d7727c472dc336380ed19))


### Code Refactoring

* Experimental features should only be enabled globally ([#1825](https://github.com/Quantinuum/guppylang/issues/1825)) ([5f01c7d](https://github.com/Quantinuum/guppylang/commit/5f01c7d6d2303bf3812496f8e91d20696b60e088))
* Remove `power` flags and rename flag `dagger` to `daggerable` and `control` to `controllable` ([#1838](https://github.com/Quantinuum/guppylang/issues/1838)) ([e903bdb](https://github.com/Quantinuum/guppylang/commit/e903bdbafbe252bde224ea1c483e10180e265bfb))
* Remove vacuous pytket extra from distributions ([#1836](https://github.com/Quantinuum/guppylang/issues/1836)) ([1fcb41f](https://github.com/Quantinuum/guppylang/commit/1fcb41fae1c8532cc624e648890badf8631c2159))

## [1.0.0-a2](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a1...guppylang-internals-v1.0.0-a2) (2026-06-08)


### ⚠ BREAKING CHANGES

* Make structs mutable by default ([#1795](https://github.com/Quantinuum/guppylang/issues/1795))
* Higher order functions with unitary modifiers ([#1768](https://github.com/Quantinuum/guppylang/issues/1768))
* Mutable structs ([#1793](https://github.com/Quantinuum/guppylang/issues/1793))
* Raise an error if control flow is present in dagger contexts ([#1794](https://github.com/Quantinuum/guppylang/issues/1794))

### Features

* Higher order functions with unitary modifiers ([#1768](https://github.com/Quantinuum/guppylang/issues/1768)) ([fb6c58f](https://github.com/Quantinuum/guppylang/commit/fb6c58f1c5191c1b3fd722034f63edbc7c8143df))
* Make structs mutable by default ([#1795](https://github.com/Quantinuum/guppylang/issues/1795)) ([6b20646](https://github.com/Quantinuum/guppylang/commit/6b206466cb1c1bb62d47943c64f05822ec739a34))
* Mutable structs ([#1793](https://github.com/Quantinuum/guppylang/issues/1793)) ([06a551d](https://github.com/Quantinuum/guppylang/commit/06a551d4f8ab902f68e610e91ef0ea380996ae51))
* Raise an error if control flow is present in dagger contexts ([#1794](https://github.com/Quantinuum/guppylang/issues/1794)) ([85e42d1](https://github.com/Quantinuum/guppylang/commit/85e42d15bf9d60dd384466f13919301300130316))


### Bug Fixes

* Comptime attribute access in struct definitions ([#1824](https://github.com/Quantinuum/guppylang/issues/1824)) ([89b39e2](https://github.com/Quantinuum/guppylang/commit/89b39e25459679b34baf2320abdf36e9371569f2))

## [1.0.0-a1](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v1.0.0-a0...guppylang-internals-v1.0.0-a1) (2026-06-04)


### ⚠ BREAKING CHANGES

* Add shared recursive definition validation for structs and enums ([#1809](https://github.com/Quantinuum/guppylang/issues/1809))
* Mark partial functions as experimental ([#1780](https://github.com/Quantinuum/guppylang/issues/1780))

### Bug Fixes

* Mark partial functions as experimental ([#1780](https://github.com/Quantinuum/guppylang/issues/1780)) ([8699d3a](https://github.com/Quantinuum/guppylang/commit/8699d3a6da6be93aedddd0d877de6bdac2a34961))
* Removed inconsistent behavior with multiple dagger modifiers. ([#1790](https://github.com/Quantinuum/guppylang/issues/1790)) ([07d0ed4](https://github.com/Quantinuum/guppylang/commit/07d0ed4237834e3e2a1e719223150d8832eb40f6))
* Upgrade tket and require pytket extra ([#1813](https://github.com/Quantinuum/guppylang/issues/1813)) ([b8e91dc](https://github.com/Quantinuum/guppylang/commit/b8e91dc6d33b09a02470709ace127639745e6642))


### Code Refactoring

* Add shared recursive definition validation for structs and enums ([#1809](https://github.com/Quantinuum/guppylang/issues/1809)) ([96dfb01](https://github.com/Quantinuum/guppylang/commit/96dfb01edc3df0b3b9c70499f4b0dc23da80d022))

## [1.0.0-a0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.33.0...guppylang-internals-v1.0.0-a0) (2026-05-29)


### ⚠ BREAKING CHANGES

* Delete redundant error message ([#1767](https://github.com/Quantinuum/guppylang/issues/1767))
* Protocol parsing ([#1754](https://github.com/Quantinuum/guppylang/issues/1754))
* Metadata Generation with Nested Modifiers ([#1691](https://github.com/Quantinuum/guppylang/issues/1691))
* Better scoping for existentials ([#1602](https://github.com/Quantinuum/guppylang/issues/1602))

### Features

* Allow index access and assignment in dagger contexts ([#1706](https://github.com/Quantinuum/guppylang/issues/1706)) ([dcdf0bb](https://github.com/Quantinuum/guppylang/commit/dcdf0bb3252a6e56037ee7009bae5cdf7edb9628))
* Protocol parsing ([#1754](https://github.com/Quantinuum/guppylang/issues/1754)) ([17282cd](https://github.com/Quantinuum/guppylang/commit/17282cdf71b9a238c737d2ddb19ad71e7e7d24d4))


### Bug Fixes

* Act upon and resolve Python 3.15 AST deprecations ([#1668](https://github.com/Quantinuum/guppylang/issues/1668)) ([618ce5b](https://github.com/Quantinuum/guppylang/commit/618ce5b9b46a11ff2df77a175107430e569fb833))
* Better scoping for existentials ([#1602](https://github.com/Quantinuum/guppylang/issues/1602)) ([0483dfd](https://github.com/Quantinuum/guppylang/commit/0483dfd334d4d31583bcb161ad9837713d136750))
* Metadata Generation with Nested Modifiers ([#1691](https://github.com/Quantinuum/guppylang/issues/1691)) ([263e919](https://github.com/Quantinuum/guppylang/commit/263e9193ce2c1c5d90a6dac9113630c718445c82))
* Prevent leaking memory in custom call compilers and checkers ([#1736](https://github.com/Quantinuum/guppylang/issues/1736)) ([100b974](https://github.com/Quantinuum/guppylang/commit/100b974cd6da8da901b7beefc0558a939a548ddc))
* Use of array subscript as argument of control modifiers ([#1708](https://github.com/Quantinuum/guppylang/issues/1708)) ([1881cb8](https://github.com/Quantinuum/guppylang/commit/1881cb8b9a12c95bffbea302f396ecd0b00152e2))


### Code Refactoring

* Delete redundant error message ([#1767](https://github.com/Quantinuum/guppylang/issues/1767)) ([2dc589a](https://github.com/Quantinuum/guppylang/commit/2dc589aaaf27d762875b96346d524d811d5201a6))

## [0.33.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.32.0...guppylang-internals-v0.33.0) (2026-04-16)


### ⚠ BREAKING CHANGES

* Support modifiers on compile time functions ([#1627](https://github.com/Quantinuum/guppylang/issues/1627))
* Support for compilation unit, subprogram and location debug metadata ([#1554](https://github.com/Quantinuum/guppylang/issues/1554))
* Joint compilation of Guppy symbols to a library ([#1495](https://github.com/Quantinuum/guppylang/issues/1495))
* Rename impls to type members in the definition store ([#1632](https://github.com/Quantinuum/guppylang/issues/1632))
* Monomorphise everything during type checking  ([#1441](https://github.com/Quantinuum/guppylang/issues/1441))
* Make frames mandatory and reduce usage of Globals ([#1628](https://github.com/Quantinuum/guppylang/issues/1628))

### Features

* Add `lazy_measure_and_reset` qsystem operation ([7b63997](https://github.com/Quantinuum/guppylang/commit/7b6399739ec24a50b605c67698e6daa474cd1c1d))
* Allow accessing generic arguments inside comptime expressions ([#1631](https://github.com/Quantinuum/guppylang/issues/1631)) ([b01c290](https://github.com/Quantinuum/guppylang/commit/b01c2902db1b6439f69d6452bbeab0684cc1a0bd))
* Integrated tests with enums and improved enum type checking ([#1617](https://github.com/Quantinuum/guppylang/issues/1617)) ([8d66bad](https://github.com/Quantinuum/guppylang/commit/8d66bad3b23234acf296431900ca3f50f69b209c))
* Joint compilation of Guppy symbols to a library ([#1495](https://github.com/Quantinuum/guppylang/issues/1495)) ([0adefdb](https://github.com/Quantinuum/guppylang/commit/0adefdb623f25c3f2caf2fc9bf28dc1883ba93f6))
* Monomorphise everything during type checking  ([#1441](https://github.com/Quantinuum/guppylang/issues/1441)) ([bde8404](https://github.com/Quantinuum/guppylang/commit/bde8404b773c25097aad726529498102fee0937b))
* Support for compilation unit, subprogram and location debug metadata ([#1554](https://github.com/Quantinuum/guppylang/issues/1554)) ([c0ff4d3](https://github.com/Quantinuum/guppylang/commit/c0ff4d38e96a3ec0857e8c9be31a7368b9f08317))
* Support modifiers on compile time functions ([#1627](https://github.com/Quantinuum/guppylang/issues/1627)) ([ca65da4](https://github.com/Quantinuum/guppylang/commit/ca65da41808d94f687b370947906d6c539b04c16))
* Upgrade hugr to v0.16.0 and tket to v0.13.0 ([#1646](https://github.com/Quantinuum/guppylang/issues/1646)) ([96f1d02](https://github.com/Quantinuum/guppylang/commit/96f1d02a1f4d65191ac0bb1d78d86f7f466e0ead))


### Bug Fixes

* Correctly store stack frames for nested function definitions ([#1625](https://github.com/Quantinuum/guppylang/issues/1625)) ([7976b14](https://github.com/Quantinuum/guppylang/commit/7976b14cc7d94781dcc44b4279da36060c712886))


### Code Refactoring

* Make frames mandatory and reduce usage of Globals ([#1628](https://github.com/Quantinuum/guppylang/issues/1628)) ([a5a02f8](https://github.com/Quantinuum/guppylang/commit/a5a02f8fa07c680503a9d16753bc40605272512a))
* Rename impls to type members in the definition store ([#1632](https://github.com/Quantinuum/guppylang/issues/1632)) ([13b9633](https://github.com/Quantinuum/guppylang/commit/13b9633a91e1d0d8486dc795cd64e4ab90520a81))

## [0.32.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.31.0...guppylang-internals-v0.32.0) (2026-04-01)


### ⚠ BREAKING CHANGES

* Prevent invalid enum attribute accesses from being treated as well-typed
* Improved error handling in modifiers ([#1580](https://github.com/Quantinuum/guppylang/issues/1580))

### Features

* Add support for enum type in `comptime` ([#1604](https://github.com/Quantinuum/guppylang/issues/1604)) ([62625f9](https://github.com/Quantinuum/guppylang/commit/62625f99306c9602b3bef9377b0551e357eeebf6))
* Improved error handling in modifiers ([#1580](https://github.com/Quantinuum/guppylang/issues/1580)) ([981eb97](https://github.com/Quantinuum/guppylang/commit/981eb97d9c52b9375fdbf5bb3be536ee92f01e74))


### Bug Fixes

* Decouple from tket and pytket dependencies ([#1615](https://github.com/Quantinuum/guppylang/issues/1615)) ([4b704e1](https://github.com/Quantinuum/guppylang/commit/4b704e131a6df6259a2499ba19e8d69a069c048f))
* Prevent invalid enum attribute accesses from being treated as well-typed ([8ab3a28](https://github.com/Quantinuum/guppylang/commit/8ab3a286aede4c90322799d822a7cb5932520f1d))
* Raise error when using an enum class in places where a variant is expected ([#1575](https://github.com/Quantinuum/guppylang/issues/1575)) ([0cc798e](https://github.com/Quantinuum/guppylang/commit/0cc798e304f384035c7da74d255127b9156d4b83))

## [0.31.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.30.0...guppylang-internals-v0.31.0) (2026-03-23)


### ⚠ BREAKING CHANGES

* **guppylang-internals:** Substitute `Branch(Note)` class in `builder.py` with `MissingBranch(Note)` in `ExpectedError` class ([#1582](https://github.com/Quantinuum/guppylang/issues/1582))
* Provide link name prefixes for enums ([#1576](https://github.com/Quantinuum/guppylang/issues/1576))
* Add enum type ([#1518](https://github.com/Quantinuum/guppylang/issues/1518))
* Allow specifying link names for lowered functions and declarations ([#1494](https://github.com/Quantinuum/guppylang/issues/1494))
* Nested modifiers completely override each other ([#1551](https://github.com/Quantinuum/guppylang/issues/1551))
* Allow validation of wasm for h2 platform ([#1532](https://github.com/Quantinuum/guppylang/issues/1532))
* Update `hugr-py` dependency incl. switching to core metadata  ([#1525](https://github.com/Quantinuum/guppylang/issues/1525))
* Remove upstreamed qualified name function for type defs ([#1522](https://github.com/Quantinuum/guppylang/issues/1522))

### Features

* Add `lazy_measure` to `std.qsystem` ([#1562](https://github.com/Quantinuum/guppylang/issues/1562)) ([ebbd4f4](https://github.com/Quantinuum/guppylang/commit/ebbd4f4eb47d0154dac0a1efe974515166a08572))
* Add enum type ([#1518](https://github.com/Quantinuum/guppylang/issues/1518)) ([57c75db](https://github.com/Quantinuum/guppylang/commit/57c75db4c1e5cd3000e934a2f598ad825b9ac2e4))
* Allow specifying link names for lowered functions and declarations ([#1494](https://github.com/Quantinuum/guppylang/issues/1494)) ([fe49819](https://github.com/Quantinuum/guppylang/commit/fe498199c0067c7586e6ac8002667a093fc2afb2))
* Allow validation of wasm for h2 platform ([#1532](https://github.com/Quantinuum/guppylang/issues/1532)) ([d4db24f](https://github.com/Quantinuum/guppylang/commit/d4db24f8a55d464541787d74ee15e54c79ab23dd))
* Automatically package user-defined extensions used in the guppy program ([#1585](https://github.com/Quantinuum/guppylang/issues/1585)) ([8c10367](https://github.com/Quantinuum/guppylang/commit/8c103671e1423c54b9df15c2183fa4ad675f899c))
* Improve error message for passing non-comptime values into comptime ([#1527](https://github.com/Quantinuum/guppylang/issues/1527)) ([f9be3bb](https://github.com/Quantinuum/guppylang/commit/f9be3bb9300e2765a3187bff49998f2d87d538c0))
* Provide a more precise error message when missed return statement is inside branch ([#1486](https://github.com/Quantinuum/guppylang/issues/1486)) ([436d032](https://github.com/Quantinuum/guppylang/commit/436d0324aded68f735d0a90608c4222120d72aff))
* Provide link name prefixes for enums ([#1576](https://github.com/Quantinuum/guppylang/issues/1576)) ([a3d047f](https://github.com/Quantinuum/guppylang/commit/a3d047f9667708e0df59058952657f792af049d5))


### Bug Fixes

* Cleanup all imports of pytket ([#1574](https://github.com/Quantinuum/guppylang/issues/1574)) ([3adcfd6](https://github.com/Quantinuum/guppylang/commit/3adcfd606657cbfd95a2916ed6d8df1557e2aa08))
* Improve error message for type definitions without a constructor ([#1579](https://github.com/Quantinuum/guppylang/issues/1579)) ([08e3397](https://github.com/Quantinuum/guppylang/commit/08e33976a6494400742ecbd1078936a0cb64de66))
* Nested modifiers completely override each other ([#1551](https://github.com/Quantinuum/guppylang/issues/1551)) ([55d2094](https://github.com/Quantinuum/guppylang/commit/55d209457d3fa2b04f10f9e31e043ea6cb8e4f8e))
* preserve sub diagnostic levels instead of always printing `Note` ([#1584](https://github.com/Quantinuum/guppylang/issues/1584)) ([824e924](https://github.com/Quantinuum/guppylang/commit/824e924a671b4a6c4e5d650ba746dd762c895c9a))
* Raise UnsupportedError for else clauses of loops ([#1514](https://github.com/Quantinuum/guppylang/issues/1514)) ([4a07f74](https://github.com/Quantinuum/guppylang/commit/4a07f74080a611efa25e6496b641e9423911cc3e))
* Remove outdated barrier when automatically inserting drops ([#1558](https://github.com/Quantinuum/guppylang/issues/1558)) ([02b87cc](https://github.com/Quantinuum/guppylang/commit/02b87cc9f37795b221183e5d92039650cb166491))
* Resolve very deep recursion inside replaced Jupyter traceback renderer ([#1544](https://github.com/Quantinuum/guppylang/issues/1544)) ([981d64a](https://github.com/Quantinuum/guppylang/commit/981d64a1af5d71e300ca523bb33c845fdea89007))


### Miscellaneous Chores

* Update `hugr-py` dependency incl. switching to core metadata  ([#1525](https://github.com/Quantinuum/guppylang/issues/1525)) ([51a0297](https://github.com/Quantinuum/guppylang/commit/51a0297b3f9c671705e806fb5efec2daac2444f2))


### Code Refactoring

* **guppylang-internals:** Substitute `Branch(Note)` class in `builder.py` with `MissingBranch(Note)` in `ExpectedError` class ([#1582](https://github.com/Quantinuum/guppylang/issues/1582)) ([6ad43e8](https://github.com/Quantinuum/guppylang/commit/6ad43e80f14b3045c22e95645317c6a3bc7cbe52))
* Remove upstreamed qualified name function for type defs ([#1522](https://github.com/Quantinuum/guppylang/issues/1522)) ([a770b89](https://github.com/Quantinuum/guppylang/commit/a770b8977b84584f15caac758f3e29d87cda47cc))

## [0.30.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.29.0...guppylang-internals-v0.30.0) (2026-02-18)


### ⚠ BREAKING CHANGES

* Revert experimental features break ([#1510](https://github.com/Quantinuum/guppylang/issues/1510))

### Features

* Improve error message for failed borrows due to failed leaf borrows  ([#1501](https://github.com/Quantinuum/guppylang/issues/1501)) ([4d484c0](https://github.com/Quantinuum/guppylang/commit/4d484c005356f489ffa0de0448f1e5ea2ebcf990))


### Bug Fixes

* Misleading error message for leaked qubits ([#1497](https://github.com/Quantinuum/guppylang/issues/1497)) ([bfd432a](https://github.com/Quantinuum/guppylang/commit/bfd432a9d522221fecb7dcc50448df2ed213e732))
* Resolve relative wasm file paths from calling file ([#1496](https://github.com/Quantinuum/guppylang/issues/1496)) ([424b05d](https://github.com/Quantinuum/guppylang/commit/424b05d6baa764bf84aafc0fb92f8bb7355f6167))
* Revert experimental features break ([#1510](https://github.com/Quantinuum/guppylang/issues/1510)) ([45b6e93](https://github.com/Quantinuum/guppylang/commit/45b6e93b4f5fafa80b57e7d647f5d5e107323030))

## [0.29.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.28.0...guppylang-internals-v0.29.0) (2026-02-11)


### ⚠ BREAKING CHANGES

* Experimental features should only be set globally ([#1489](https://github.com/Quantinuum/guppylang/issues/1489))
* Allow panicking with different signal values ([#1461](https://github.com/Quantinuum/guppylang/issues/1461))

### Features

* Add function to swap two array elements that lowers to hugr swap op ([#1459](https://github.com/Quantinuum/guppylang/issues/1459)) ([15da521](https://github.com/Quantinuum/guppylang/commit/15da521d27354d294dd7f69c4494f9a1bc4d7032))
* Allow panicking with different signal values ([#1461](https://github.com/Quantinuum/guppylang/issues/1461)) ([e624d4f](https://github.com/Quantinuum/guppylang/commit/e624d4f8b99dc2db7207f3148e8b2e378cfeb648))
* Compile time array indexing linearity check for literal indices ([#1469](https://github.com/Quantinuum/guppylang/issues/1469)) ([e384b52](https://github.com/Quantinuum/guppylang/commit/e384b52c40f051248f205d704f79084777a0cfea))


### Bug Fixes

* Misleading error message when trying to load a list of numpy integers using comptime ([#1484](https://github.com/Quantinuum/guppylang/issues/1484)) ([0c270c8](https://github.com/Quantinuum/guppylang/commit/0c270c87bdeeaf85169bc0451fd6f47d3462b98c))


### Code Refactoring

* Experimental features should only be set globally ([#1489](https://github.com/Quantinuum/guppylang/issues/1489)) ([de0a318](https://github.com/Quantinuum/guppylang/commit/de0a3188653ca47c74301bfdfd8f623137ac43b2))

## [0.28.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.27.0...guppylang-internals-v0.28.0) (2026-02-04)


### ⚠ BREAKING CHANGES

* Tket is now a non-optional dependency. Most systems already have this installed, rerunning the package manager should fix any issues.

### Features

* Label `FuncDefn`s with qualified names in HUGR ([#1452](https://github.com/Quantinuum/guppylang/issues/1452)) ([a92f274](https://github.com/Quantinuum/guppylang/commit/a92f274a14668b7ac88713a69a6902aca62d4483))
* Make tket a non-optional dependency ([#1440](https://github.com/Quantinuum/guppylang/issues/1440)) ([4af4360](https://github.com/Quantinuum/guppylang/commit/4af4360495c9d6155e69310d5bfb8f22953fc1ff))
* use hugr used_extensions in engine.py ([#1451](https://github.com/Quantinuum/guppylang/issues/1451)) ([c16b96b](https://github.com/Quantinuum/guppylang/commit/c16b96bd5dc6ab4df13e3242ffe55279b317dd7e))


### Bug Fixes

* Add a copy before fallible `synthesize_call` call  ([#1460](https://github.com/Quantinuum/guppylang/issues/1460)) ([84137c3](https://github.com/Quantinuum/guppylang/commit/84137c39b7e8ca24142ffe73afcce6a1bcceffe2))
* Raise type inference error when not all function argument types could be resolved. ([#1439](https://github.com/Quantinuum/guppylang/issues/1439)) ([4120d59](https://github.com/Quantinuum/guppylang/commit/4120d590917245258d69ceb07c763c7633c7c5f8)), closes [#1437](https://github.com/Quantinuum/guppylang/issues/1437)
* Remove leading tab characters from diagnostics during rendering ([#1447](https://github.com/Quantinuum/guppylang/issues/1447)) ([a1cf792](https://github.com/Quantinuum/guppylang/commit/a1cf792deaf90e31721505ac17fd4911737e6c26)), closes [#1101](https://github.com/Quantinuum/guppylang/issues/1101)
* Support comptime expressions in subscript assignments ([#1433](https://github.com/Quantinuum/guppylang/issues/1433)) ([108c104](https://github.com/Quantinuum/guppylang/commit/108c104d55ecb052d4d7c363062f444efc689724)), closes [#1363](https://github.com/Quantinuum/guppylang/issues/1363)
* Support more cases of comptime subscripts ([#1436](https://github.com/Quantinuum/guppylang/issues/1436)) ([9aefdcc](https://github.com/Quantinuum/guppylang/commit/9aefdcc50b142acf842cf60314b5bccc49e01614)), closes [#1435](https://github.com/Quantinuum/guppylang/issues/1435)

## [0.27.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.26.0...guppylang-internals-v0.27.0) (2026-01-08)


### ⚠ BREAKING CHANGES

* The first argument to `add_unitarity_metadata` is now named `node`
instead of `func`, since its type was raised to allow for more HUGR
nodes to be fed. Migration is trivial. 
* `DiagnosticsRenderer.PREFIX_CONTEXT_LINES` constant has been removed.

### Features

* Add qubit hints on Guppy functions, allowing elision when building emulators ([#1378](https://github.com/Quantinuum/guppylang/issues/1378)) ([b7f10c6](https://github.com/Quantinuum/guppylang/commit/b7f10c6798aa20841fae844084d8a1606661fd7b)), closes [#1297](https://github.com/Quantinuum/guppylang/issues/1297)
* Add unsafe array take and put operations ([#1165](https://github.com/Quantinuum/guppylang/issues/1165)) ([7f342e7](https://github.com/Quantinuum/guppylang/commit/7f342e788e2f179382bab46dcc7e69a24dd64de3))
* **internals:** update to hugr-py 0.15 ([#1418](https://github.com/Quantinuum/guppylang/issues/1418)) ([cf970ba](https://github.com/Quantinuum/guppylang/commit/cf970ba7403a126fbd5d2fd53445e65270581df4))


### Bug Fixes

* Add a line break for printing WASM files ([#1386](https://github.com/Quantinuum/guppylang/issues/1386)) ([495aba5](https://github.com/Quantinuum/guppylang/commit/495aba5b9bb2218224193c7b2da2c5586744505a))
* added deepcopy in `OverloadedFunctionDef.{check_call,synthesize_call}` ([#1426](https://github.com/Quantinuum/guppylang/issues/1426)) ([9be6fef](https://github.com/Quantinuum/guppylang/commit/9be6fefcdfb9fc9eb1025774d2dd2727b3e719b1))
* **checker:** handle imported ParamDef with aliases in expr_checker ([#1385](https://github.com/Quantinuum/guppylang/issues/1385)) ([f2838a3](https://github.com/Quantinuum/guppylang/commit/f2838a34a315599c5b46eae92b72e9758e428a16))
* Convert symbolic pytket circuits angle inputs into rotations ([#1425](https://github.com/Quantinuum/guppylang/issues/1425)) ([4724d90](https://github.com/Quantinuum/guppylang/commit/4724d9039d8dffae8fd939f62ae80ec307d8918a))
* Ensure errors from `[@wasm](https://github.com/wasm)_module` are rendered correctly ([#1398](https://github.com/Quantinuum/guppylang/issues/1398)) ([a6a539f](https://github.com/Quantinuum/guppylang/commit/a6a539fe07cc94f4a788fef506969e4c9027faee)), closes [#1397](https://github.com/Quantinuum/guppylang/issues/1397)
* Fix another wasm diagnostics rendering issue ([#1399](https://github.com/Quantinuum/guppylang/issues/1399)) ([6604175](https://github.com/Quantinuum/guppylang/commit/660417542f2b36c387e73765f8647c11cd3d1a7b))
* Fix Hugr generation for tuples in `Result` and `Either` ([#1395](https://github.com/Quantinuum/guppylang/issues/1395)) ([f8b0d47](https://github.com/Quantinuum/guppylang/commit/f8b0d47eb275aae3f5ba804dfeb3640c4a3baef6)), closes [#1388](https://github.com/Quantinuum/guppylang/issues/1388)
* improve diagnostics rendering ([#1382](https://github.com/Quantinuum/guppylang/issues/1382)) ([e7ce7f6](https://github.com/Quantinuum/guppylang/commit/e7ce7f6d1a4f2b12ff680a6e54dae96637c5fa92))
* Stop parsing entrypoints twice ([#1410](https://github.com/Quantinuum/guppylang/issues/1410)) ([4a167e5](https://github.com/Quantinuum/guppylang/commit/4a167e5642cedc8f47ad027ed08483caa1558830))
* Support comptime expressions in generic argument applications ([#1409](https://github.com/Quantinuum/guppylang/issues/1409)) ([c1aad34](https://github.com/Quantinuum/guppylang/commit/c1aad346adb15e3636e5586987422d74e36189a1)), closes [#1087](https://github.com/Quantinuum/guppylang/issues/1087)

## [0.26.0](https://github.com/Quantinuum/guppylang/compare/guppylang-internals-v0.25.0...guppylang-internals-v0.26.0) (2025-12-11)


### ⚠ BREAKING CHANGES

* `FunctionType` constructor no longer accepts the `input_names` argument. Instead, input names should be provided as an optional argument to `FuncInput`
* Removed `guppylang_internals.nodes.ResultExpr` Moved `guppylang_internals.std._internal.checker.{TAG_MAX_LEN, TooLongError}` to `guppylang_internals.std._internal.compiler.platform`
* 
* The `tag` field of `guppylang_internals.nodes.{ResultExpr, StateResultExpr}` has been replaced with a const `tag_value` and a `tag_expr` expression
* `guppylang_internals.tys.ty.SumType` has been removed
* 
* `modifier_checker.check_modified_block_signature` now requires the `ModifiedBlock` as first argument

### Features

* Allow dynamic tag and signal in `panic`/`exit` ([#1327](https://github.com/Quantinuum/guppylang/issues/1327)) ([bae0da1](https://github.com/Quantinuum/guppylang/commit/bae0da1d42eea88d34c5c7bdd3d7f8a2504f1501))
* Unitarity annotations for functions ([#1292](https://github.com/Quantinuum/guppylang/issues/1292)) ([54dc200](https://github.com/Quantinuum/guppylang/commit/54dc200de881d065d3ee92bdc9a8ca076990d412))
* Validate signatures against wasm file ([#1339](https://github.com/Quantinuum/guppylang/issues/1339)) ([e57059b](https://github.com/Quantinuum/guppylang/commit/e57059b0ed61e6d76492e52d2a6f8c83f421e46b))


### Bug Fixes

* Allow comptime string arguments as result tags ([#1354](https://github.com/Quantinuum/guppylang/issues/1354)) ([cdc5c68](https://github.com/Quantinuum/guppylang/commit/cdc5c680879ae160bb592212cc8ed2fe6fc9ddbe))
* Fix calls with comptime args inside comptime functions ([#1360](https://github.com/Quantinuum/guppylang/issues/1360)) ([8321303](https://github.com/Quantinuum/guppylang/commit/83213034a3c74e158bb58bbd1ff34ab7d253d981)), closes [#1359](https://github.com/Quantinuum/guppylang/issues/1359)
* Fix internal compiler error when returning generic functions as values in comptime ([#1337](https://github.com/Quantinuum/guppylang/issues/1337)) ([8e2eba7](https://github.com/Quantinuum/guppylang/commit/8e2eba7e75e965405a903308b237344b83a3b168)), closes [#1335](https://github.com/Quantinuum/guppylang/issues/1335)
* Handle subscript borrows involving index coercions ([#1358](https://github.com/Quantinuum/guppylang/issues/1358)) ([aee0dd8](https://github.com/Quantinuum/guppylang/commit/aee0dd8b34932b6badef6b9336a7f350e241815b)), closes [#1356](https://github.com/Quantinuum/guppylang/issues/1356)


### Miscellaneous Chores

* Remove `SumType` ([#1345](https://github.com/Quantinuum/guppylang/issues/1345)) ([b914dfe](https://github.com/Quantinuum/guppylang/commit/b914dfe374a6d7c2a4fe9f95d4f6e8f2ac0675e7))


### Code Refactoring

* Implement `result` using overloads instead of a custom node ([#1361](https://github.com/Quantinuum/guppylang/issues/1361)) ([1da2c5d](https://github.com/Quantinuum/guppylang/commit/1da2c5dbb82bf6da35949b505a69f4e2f51acd3b))
* Store function argument names in `FuncInput` ([#1286](https://github.com/Quantinuum/guppylang/issues/1286)) ([b701840](https://github.com/Quantinuum/guppylang/commit/b70184098a65cde48c82da89ccbb4e50d1750f1d))

## [0.25.0](https://github.com/quantinuum/guppylang/compare/guppylang-internals-v0.24.0...guppylang-internals-v0.25.0) (2025-10-28)


### ⚠ BREAKING CHANGES

* (guppy-internals) Arrays are now lowered to `borrow_array`s instead of `value_array`s so elements do no longer need to be wrapped in options during lowering.
* `checker.core.requires_monomorphization` renamed into `require_monomorphization` and now operating on all parameters simultaneously `tys.subst.BoundVarFinder` removed. Instead, use the new `bound_vars` property on types, arguments, and consts. `tys.parsing.parse_parameter` now requires a `param_var_mapping`.

### Features

* compiler for modifiers ([#1287](https://github.com/quantinuum/guppylang/issues/1287)) ([439ff1a](https://github.com/quantinuum/guppylang/commit/439ff1ae6bd872bb7a6eb5441110d2febebd1e47))
* modifiers in CFG and its type checker (experimental) ([#1281](https://github.com/quantinuum/guppylang/issues/1281)) ([fe85018](https://github.com/quantinuum/guppylang/commit/fe8501854507c3c43cec2f26bba75198766a4a17))
* Turn type parameters into dependent telescopes ([#1154](https://github.com/quantinuum/guppylang/issues/1154)) ([b56e056](https://github.com/quantinuum/guppylang/commit/b56e056a6b4795c778ed8124a09a194fb1d97dda))
* update hugr, tket-exts and tket ([#1305](https://github.com/quantinuum/guppylang/issues/1305)) ([6990d85](https://github.com/quantinuum/guppylang/commit/6990d850170e6901f60ef1d1e718c99349105b56))
* Use `borrow_array` instead of `value_array` for array lowering ([#1166](https://github.com/quantinuum/guppylang/issues/1166)) ([f9ef42b](https://github.com/quantinuum/guppylang/commit/f9ef42b2baf61c3e1c2cfcf7bd1f3bcac33a1a25))


### Bug Fixes

* compilation of affine-bounded type variables ([#1308](https://github.com/quantinuum/guppylang/issues/1308)) ([49ecb49](https://github.com/quantinuum/guppylang/commit/49ecb497bf450d0853baec1de9c516a3804a80eb))
* Detect unsolved generic parameters even if they are unused ([#1279](https://github.com/quantinuum/guppylang/issues/1279)) ([f830db0](https://github.com/quantinuum/guppylang/commit/f830db00c416cfc1e9fe7ec70c612b6b558aa740)), closes [#1273](https://github.com/quantinuum/guppylang/issues/1273)
* Fix bug in symbolic pytket circuit loading with arrays ([#1302](https://github.com/quantinuum/guppylang/issues/1302)) ([e6b90e8](https://github.com/quantinuum/guppylang/commit/e6b90e8e4d275d36514a75e87eb097383495a291)), closes [#1298](https://github.com/quantinuum/guppylang/issues/1298)
* Improve track_hugr_side_effects, adding Order edges from/to Input/Output ([#1311](https://github.com/quantinuum/guppylang/issues/1311)) ([3c6ce7a](https://github.com/quantinuum/guppylang/commit/3c6ce7aaf7a1c93c6412501976fc97afd61a062d))
* multiline loop arguments  ([#1309](https://github.com/quantinuum/guppylang/issues/1309)) ([836ef72](https://github.com/quantinuum/guppylang/commit/836ef722d8f8bdb02c56e5f06934246a718e68d3))

## [0.24.0](https://github.com/quantinuum/guppylang/compare/guppylang-internals-v0.23.0...guppylang-internals-v0.24.0) (2025-09-19)


### ⚠ BREAKING CHANGES

* `guppylang_internals.decorator.extend_type` now returns a `GuppyDefinition` by default. To get the previous behaviour of returning the annotated class unchanged, pass `return_class=True`.
* `TypeDef`s now require a `params` field
* guppylang_internals.ty.parsing.parse_function_io_types replaced with parse_function_arg_annotation and check_function_arg
* Significant changes to the WASM decorators, types and operations
* Deleted `guppylang_internals.nodes.{IterHasNext, IterEnd}`
* guppylang_internals.tracing.unpacking.update_packed_value now returns a bool signalling whether the operation was successful.
* `CompilationEngine` now initialises all its fields
* Calling `CompilationEngine.reset` no longer nullifies `additional_extensions`
* `CompilationEngine.register_extension` no longer adds duplicates to the `additional_extensions` list

### Features

* Infer type of `self` arguments ([#1192](https://github.com/quantinuum/guppylang/issues/1192)) ([51f5a2b](https://github.com/quantinuum/guppylang/commit/51f5a2b3a9b06bc4ab054f32a4d07f7395df8ff4))


### Bug Fixes

* Add init to CompilationEngine; don't trash additional_extensions ([#1256](https://github.com/quantinuum/guppylang/issues/1256)) ([e413748](https://github.com/quantinuum/guppylang/commit/e413748532db3895cab4925a222177a4fa3fd61b))
* Allow generic specialization of methods ([#1206](https://github.com/quantinuum/guppylang/issues/1206)) ([93936cc](https://github.com/quantinuum/guppylang/commit/93936cc275c56dd856d11fabc7aac20176304147)), closes [#1182](https://github.com/quantinuum/guppylang/issues/1182)
* Correctly update borrowed values after calls and catch cases where it's impossible ([#1253](https://github.com/quantinuum/guppylang/issues/1253)) ([3ec5462](https://github.com/quantinuum/guppylang/commit/3ec54627729b49689da006a743e9e2c359cd3728))
* Fix `nat` constructor in comptime functions ([#1258](https://github.com/quantinuum/guppylang/issues/1258)) ([e257b6f](https://github.com/quantinuum/guppylang/commit/e257b6fc2fe3793d6d8f63feca83bf5ed6643673))
* Fix incorrect leak error for borrowing functions in comptime ([#1252](https://github.com/quantinuum/guppylang/issues/1252)) ([855244e](https://github.com/quantinuum/guppylang/commit/855244e2d5e3aeb04c2028f9f2310dba0e74210a)), closes [#1249](https://github.com/quantinuum/guppylang/issues/1249)
* wasm module updates based on tested lowering ([#1230](https://github.com/quantinuum/guppylang/issues/1230)) ([657cea2](https://github.com/quantinuum/guppylang/commit/657cea27af00a9c02e8d1a3190db535bbd1e7981))


### Miscellaneous Chores

* Delete unused old iterator AST nodes ([#1215](https://github.com/quantinuum/guppylang/issues/1215)) ([2310897](https://github.com/quantinuum/guppylang/commit/231089750e33cf70754e5218feed64053c558c17))

## [0.23.0](https://github.com/quantinuum/guppylang/compare/guppylang-internals-v0.22.0...guppylang-internals-v0.23.0) (2025-08-19)


### ⚠ BREAKING CHANGES

* `check_rows_match` no longer takes `globals` Deleted `GlobalShadowError` and `BranchTypeError.GlobalHint`

### Bug Fixes

* Fix globals vs locals scoping behaviour to match Python ([#1169](https://github.com/quantinuum/guppylang/issues/1169)) ([a6a91ca](https://github.com/quantinuum/guppylang/commit/a6a91ca32ad7c67bf1d733eb26c016a2662256ef))
* Fix scoping issues with comprehensions in comptime expressions ([#1218](https://github.com/quantinuum/guppylang/issues/1218)) ([0b990e2](https://github.com/quantinuum/guppylang/commit/0b990e2b006c31352675004aec63a857f03a0793))


### Documentation

* use results sequence protocol for simplicity ([#1208](https://github.com/quantinuum/guppylang/issues/1208)) ([f9c1aee](https://github.com/quantinuum/guppylang/commit/f9c1aee38776c678660ede5495989ac4d75baaeb))

## [0.22.0](https://github.com/quantinuum/guppylang/compare/guppylang-internals-v0.21.2...guppylang-internals-v0.22.0) (2025-08-11)


### ⚠ BREAKING CHANGES

* RangeChecker has been deleted.

### Features

* Add float parameter inputs to symbolic pytket circuits ([#1105](https://github.com/quantinuum/guppylang/issues/1105)) ([34c546c](https://github.com/quantinuum/guppylang/commit/34c546c3b5787beb839687fdbf4db8bc94f36c4a)), closes [#1076](https://github.com/quantinuum/guppylang/issues/1076)
* Allow custom start and step in `range` ([#1157](https://github.com/quantinuum/guppylang/issues/1157)) ([a1b9333](https://github.com/quantinuum/guppylang/commit/a1b9333712c74270d5efaaa72f83d6b09047c068))
* Improve codegen for array unpacking ([#1106](https://github.com/quantinuum/guppylang/issues/1106)) ([f375097](https://github.com/quantinuum/guppylang/commit/f3750973a719b03d27668a3ae39f58c8424deffc))
* Insert drop ops for affine values ([#1090](https://github.com/quantinuum/guppylang/issues/1090)) ([083133e](https://github.com/quantinuum/guppylang/commit/083133e809873fce265bb78547fc3e519cb66ea1))


### Bug Fixes

* Fix builtins mock escaping the tracing scope ([#1161](https://github.com/quantinuum/guppylang/issues/1161)) ([a27a5c1](https://github.com/quantinuum/guppylang/commit/a27a5c19560d76e46678f846476ea86e873ac8ac))

## [0.21.1](https://github.com/quantinuum/guppylang/compare/guppylang-internals-v0.21.0...guppylang-internals-v0.21.1) (2025-08-05)


### Bug Fixes

* **guppylang-internals:** Fix circular import for custom decorators ([#1146](https://github.com/quantinuum/guppylang/issues/1146)) ([d8474d8](https://github.com/quantinuum/guppylang/commit/d8474d8af3d394275268cd3d0754ff06ecb9bcc2)), closes [#1145](https://github.com/quantinuum/guppylang/issues/1145)
* Support `None` value ([#1149](https://github.com/quantinuum/guppylang/issues/1149)) ([7f606c7](https://github.com/quantinuum/guppylang/commit/7f606c778d98312a0d1c4a9c7a27448c24d80585)), closes [#1148](https://github.com/quantinuum/guppylang/issues/1148)


### Documentation

* Fix docs build ([#1142](https://github.com/quantinuum/guppylang/issues/1142)) ([4dfd575](https://github.com/quantinuum/guppylang/commit/4dfd575bcdfdf1e2db4e61f2f406fff27e0c08f7))

## [0.21.0](https://github.com/quantinuum/guppylang/compare/guppylang-internals-v0.20.0...guppylang-internals-v0.21.0) (2025-08-04)


### ⚠ BREAKING CHANGES

* All compiler-internal and non-userfacing functionality is moved into a new `guppylang_internals` package

### Code Refactoring

* Split up into `guppylang_internals` package ([#1126](https://github.com/quantinuum/guppylang/issues/1126)) ([81d50c0](https://github.com/quantinuum/guppylang/commit/81d50c0a24f55eca48d62e4b0275ef2126c5e626))
