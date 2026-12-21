# ReclaimLoop UI refinement

The isolated worktree starts at `2ae5522`, which includes the committed ReclaimLoop branding and release work. The refinement keeps the same navigation, endpoints, role boundaries, evidence workflow, and impact calculations.

## Scoped references

REA 7.2.0 ran `analyze-javascript-application <two-module-slice> --semantic-analysis structure-only --analysis-timeout-ms 45000 --json` on the transpiled shadcn Skeleton and Motion reduced-motion hook. Both modules parsed, with zero parse failures. Parent evidence ID `ev_26fe5285c37d7bc8a210c19dfa0a387ea125e013b2d1c8d59380676f47aac55b`. This was static syntax analysis. It did not measure component accessibility or execute upstream code.

- shadcn/ui Skeleton illustrates a visual placeholder with neutral geometry. The ReclaimLoop skeleton follows in-flight requests and pairs the placeholder with text announced by a status region. [MIT source](https://github.com/shadcn-ui/ui/blob/b37b8de86abf8da35698ac8a0249118959330ed6/apps/v4/registry/new-york-v4/ui/skeleton.tsx)
- Motion illustrates honoring the system reduced-motion setting. The existing CSS media query also disables the new skeleton and interaction animation. [MIT source](https://github.com/motiondivision/motion/blob/95c12c662dafdc03a923567d930a132b33e585f4/packages/framer-motion/src/utils/reduced-motion/use-reduced-motion.ts)
- Tremor, Lucide, and MapLibre received README-level review. The interface keeps explicit units, the existing Lucide icon family and a masked MapLibre layer with a keyboard-accessible list. Existing package licenses are Lucide ISC and MapLibre BSD-3-Clause. Tremor is Apache-2.0. [Tremor](https://github.com/tremorlabs/tremor/tree/ca4d588f47820ff3d514d37fa4ee08a4222dec11), [Lucide](https://github.com/lucide-icons/lucide/tree/800d7ece06c5849706e449a2de95437cdc769bf8), [MapLibre](https://github.com/maplibre/maplibre-gl-js/tree/af818e1b7628f6282aae95a921f033f2a89af543)

The branding mark is original. The hero photograph was generated for this UI and is decorative. It is separate from uploaded and reviewed evidence. No reference source or dependency was added.
