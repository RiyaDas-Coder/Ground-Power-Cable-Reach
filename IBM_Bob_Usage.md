# IBM Bob Usage Guide - Ground Power Cable Reach

This document outlines how **IBM Bob** was applied to create the **Ground Power Cable Reach** tool.

## 1. Role & Persona Definition
IBM Bob operated as a **Senior Python Desktop Developer** skilled in radial distance calculations, cable arc rendering, and slider event bindings in Tkinter.

## 2. Prompt Engineering Strategy
* **Radial Distance Calculation:** Instructed Bob to compute Euclidean distance between the GPU generator node and aircraft power receptacle, comparing it against maximum cable length limits.
* **Visual Arc Rendering:** Painted a dynamic curved line representing the deployed power cable.

## 3. Iterative Refinement & Collaboration Workflow
1. **Canvas Viewport:** Rendered an aircraft parking stand with a designated fuselage power connection point.
2. **Slider Integration:** Connected cable length sliders to live arc radius redraws.
3. **Status Feedback:** Added clear readouts confirming whether cable tension is safe.

## 4. Verification & Testing
Tested distance calculation math across various GPU placement coordinates.