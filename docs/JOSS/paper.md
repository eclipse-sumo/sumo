---
title: "Eclipse SUMO: A software suite for microscopic transportation system simulations"

tags:
  - C++
  - Python
  - civil engineering
  - traffic simulation
  - emissions
  - dynamic traffic assignment

authors:
  - name: Robert Alms
    orcid: 0000-0001-9950-3596
    affiliation: 1
  - name: Pablo Alvarez Lopez
    orcid: 0000-0002-0651-6767
    affiliation: 1
  - name: Angelo Banse
    orcid: 0000-0001-7615-627X
    affiliation: 1
  - name: Mirko Barthauer
    orcid: 0000-0003-3177-3260
    affiliation: 1
  - name: Michael Behrisch
    orcid: 0000-0002-0032-7930
    affiliation: 1
  - name: Benjamin Couéraud
    orcid: 0009-0001-3739-730X
    affiliation: 1
  - name: Jakob Erdmann
    orcid: 0000-0002-4195-4535
    affiliation: 1
  - name: Yun-Pang Flötteröd
    orcid: 0000-0003-3620-2715
    affiliation: 1
  - name: Robert Hilbrich
    orcid: 0000-0003-3793-3982
    affiliation: 1
  - name: Ronald Nippold
    orcid: 0000-0003-4837-8021
    affiliation: 1
  - name: Peter Wagner
    orcid: 0000-0001-9097-8026
    affiliation: 1

affiliations:
 - name: German Aerospace Center (DLR), Institute of Transportation Systems, Berlin, Germany
   index: 1

date: 24 June 2025
bibliography: paper.bib
---

# Summary

Simulating a transportation system microscopically requires a solid framework that maps real-life characteristics into the software. The Simulation of Urban MObility (SUMO) suite [@SUMO2018] features a wide range of software tools to facilitate research and application projects alike, and to help users to set-up a traffic simulation for a chosen real-world or synthetic area with minimum effort. At its heart is the simulation itself (in form of a C++ command line, as well as a GUI application), and an editor for transportation networks (netedit), which can run any scenario from a single intersection up to a multi-modal network the size of the city of Berlin, Germany. In practice, network size is only limited by the available hardware and, perhaps, the patience of the user. A wide range of methods is built not only into the simulation itself but also into several hundred accompanying Python tools to help assess the impact of any changes to the base scenario — such as changes in travel times, capacity, emissions, and more. In addition to that, `SUMO` can be controlled externally e.g. by Python scripts via libsumo or the TraCI library, thereby extending what can be done with it.

# Statement of need

Microscopic simulations of multi-modal transportation networks require a description of the network, and a detailed plan for how objects (motorized and non-motorized vehicles, persons, goods) move through such a network. In the case of `SUMO`, this is achieved by assigning a route to each object in the simulation network that it has to follow from origin to destination, starting at a particular moment in time. The sum of all these trips is the so called origin-destination matrix, which is generally time-dependent. `SUMO` excels especially at the detailed modelling of how individual objects move in transportation networks. It is weaker, however, when it comes to the computation of the demand itself, which can be achieved by other, more dedicated tools like [TAPAS](https://github.com/DLR-VF/TAPAS/) [@Heinrichs:2017] or MATSim [@MATSim:2016].

For larger networks, an additional step is needed to convert the demand (the time-dependent origin-destination matrix) into the routes that objects actually follow through the network. Since the route of each object depends on the traffic caused by all other objects, this dynamic traffic assignment seeks an equilibrium in which the chosen routes are consistent with the traffic they produce. This fairly old, but still prevailing concept (first ideas date back to 1924 [@Knight1924]) was formalized by Wardrop [@Wardrop:1952] and Beckmann et al. [@BeckmannEtAl:1955], and comes in several flavors such as user equilibrium (UE) and stochastic user equilibrium (SUE). `SUMO` contains several tools to compute these equilibria, again in the form of Python scripts that repeatedly start the simulation with changing routes until such an equilibrium is achieved, providing route-choice methods after Gawron [@Gawron1998] or the Logit mechanism.

`SUMO` has been designed to be useful in the assessment of a wide range of transport questions. These include the estimation of new control algorithms for traffic signals, the exploration of on-demand public transport services, and the improvement of railway operations, for which the modelling of railway systems, vehicles, and infrastructure has been considerably improved in recent years. It can even be utilized to simulate electrical autonomous air-taxis, but this is currently not in the main focus of the development. `SUMO` is used by a broad community, from researchers and engineers in academia and industry working in traffic engineering, transport planning, and intelligent transport systems (including co-simulation with external driving simulators) to educators, and even to laypersons who answer all kinds of what-if questions about their own transportation systems.

The software is also integrated into teaching at the TH Wildau, TU Munich, and TU Berlin, to name but a few. Many tutorials exist and have been extended in order to teach traffic modelling and simulation[^1].

[^1]: See: [https://sumo.dlr.de/docs/Tutorials/](https://sumo.dlr.de/docs/Tutorials/)

# Software design

`SUMO` was initiated over 25 years ago, when no comparable open-source traffic simulation framework existed, making the development of a new software platform the only viable option. The software is a modular framework providing a toolchain that progresses from network generation and demand modelling, through routing, to simulation and output generation. It is complemented by graphical applications and command-line tools for network editing, visualization, and analysis. Its simulation core emphasizes computational efficiency and deterministic execution on shared-memory systems, prioritizing single-core performance over multi-core parallelization, which remains under development and does not yet provide meaningful speed gains. It supports both microscopic and mesoscopic simulation modes, allowing a trade-off between accuracy and performance, and offers a number of established driver models from which users can select according to their specific use case. Portability was a key design objective, achieved through the use of C++, Python, and platform-independent libraries to support Windows, Linux, and macOS. Moreover, interoperability with external software is provided through standardized XML-based input and output formats, with additional support for CSV and Parquet exports (the latter still experimental), as well as the APIs TraCI (remote, multi-language, multi-client) and libsumo (in-process) for simulation control and co-simulation.

The distribution also bundles a set of extensions, which originate from external development efforts. These components, including hybridPy, Cadyts, LiSuM, and SAGA, extend `SUMO` functionality for tasks such as demand generation, calibration, traffic signal control integration, and activity-based demand modelling, with varying levels of maintenance and support.[^2]

[^2]: See: [https://sumo.dlr.de/docs/Contributed/](https://sumo.dlr.de/docs/Contributed/). Some components, such as SAGA, additionally require external software.

# Software quality assurance

`SUMO` employs an extensive automated testing framework. This includes C++ unit tests based on GoogleTest, as well as application-level regression and integration tests managed with TextTest. Automated CI builds and tests are triggered by code changes and pull requests, providing early feedback on potential issues. In addition, nightly builds execute further tests across different configurations and platforms, including Windows, Linux, and macOS. Test results and code coverage reports help monitor software quality and detect regressions.

# Research impact statement

Since its inception in 2001, `SUMO` has established itself as one of the world's leading open-source traffic simulation platforms. It has been downloaded nearly half a million times on SourceForge alone, by users from 203 countries[^3] and is maintained by DLR's core development team and an active community of over 160 contributors[^4], with more than 78,000 commits in the project git history, accompanied by approximately 627,000 words of online documentation. Continuous development is reflected in a regular release cycle, with up to four new versions published each year, all of which are recorded on Zenodo since 2023 ([SUMO on Zenodo](https://doi.org/10.5281/zenodo.8345518)). The scientific impact is demonstrated by over 14,000 citations on Google Scholar (accessed 4 December 2026) across its five most cited publications [@SUMO2018; @KrajzewiczEtAl2012; @BehrischEtAl2011; @KrajzewiczEtAl2002; @Krajzewicz2010]. Beyond direct use, it also underpins the Veins and Eclipse MOSAIC simulation frameworks and co-simulation with the CARLA driving simulator [@Carla]. The ecosystem is further supported by the `SUMO` conference (since 2013), which attracts around 50–100 participants annually and includes tutorials, Q&A sessions, scientific talks, posters, and workshops. Since 2018, `SUMO` has also been a project within the Eclipse Foundation.

Overall, these metrics highlight SUMO's significant impact on transportation research and its role as a widely recognized platform for studying multimodal traffic operations, intelligent railway and transportation systems, as well as emerging mobility concepts.

[^3]: See: [sourceforge.net/projects/sumo](https://sourceforge.net/projects/sumo/files/sumo/stats/map?dates=2002-01-13%20to%202026-06-11)

[^4]: See: [AUTHORS](https://github.com/eclipse-sumo/sumo/blob/main/AUTHORS)

# State of the field

The commercial counterparts to `SUMO`, such as PTV Vissim, Aimsun Next, and TransModeler, are established tools for detailed traffic simulation but are closed-source with proprietary data formats, whereas `SUMO` is fully open in code and data formats. Among open-source tools, especially regarding transport demand and the computation of the user equilibrium, the best-known tool is MATSim [@MATSim:2016], which iteratively re-simulates complete travel chains until the user equilibrium is reached, while `SUMO` focuses on microscopic traffic dynamics. A non-simulation-based approach for traffic assignment is dyntapy [@Ortmann2022]. For more traffic-flow-oriented tooling, we refer to Martin Treiber's [movsim](https://github.com/movsim/movsim) [@Treiber:2010] or Open Traffic Sim [@opentrafficsim]. On the other side of the spectrum, there are simulators focusing on very detailed single-vehicle models, including their sensors, such as CARLA [@Carla].

# Outlook and use cases

The following example has been picked as a use case where the simulation induces crashes deliberately. While not the original intention in SUMO's design, crashes and traffic safety are highly relevant topics of research. While this may seem simple in principle, investigations are needed to better understand how to simulate this in order to reproduce known results from traffic safety research. One of the very early attempts in this regard was made by @DarzentasEtAl1980, and we have set up a simulation that replicates the setup of this work. Furthermore, there are known results that state that the number of crashes at such a three-arm intersection is a safety performance function of the two flows $q_{\text{major}}$ and $q_{\text{minor}}$. It is not to be expected that `SUMO` reproduces this out of the box; nevertheless a first result for the simulated crash probability as a function of the two flows is presented in \autoref{fig:pCrash}.

![Crash probability as function of qMajor and qMinor.\label{fig:pCrash}](pCrash-vs-qMaj-qMin.png)

# AI usage disclosure

Over more than 25 years of development, the vast majority of the SUMO code base was written without the assistance of generative AI. More recently, AI tools have begun to assist in fixing bugs, closing issues, improving documentation and translation[^5], and developing new features; such contributions, however, remain a small fraction of the overall code base. In 2026, we started requiring the declaration of AI co-authorship and have already accepted PRs co-authored by tools such as Google Antigravity, OpenAI Codex, GitHub's Copilot SWE agent. All AI-assisted contributions, whether from the development team or the community, undergo the same human review and automated testing as any other contribution before being merged. The project's [AGENTS.md](https://github.com/eclipse-sumo/sumo/blob/main/AGENTS.md) file provides guidance for AI-generated contributions. Qwen 3.8 (27B) assisted in revising this manuscript; all statements and stylistic choices are our own, and we take full responsibility for the final content.

[^5]: See: [SUMO Translating](https://sumo.dlr.de/docs/Developer/Translating.html)

# Acknowledgements

We acknowledge financial support by the German Aerospace Center and by multiple projects and related funding that have supported SUMO's development over the years. Furthermore, we thank the Eclipse Foundation for hosting the project.

The author list reflects the SUMO core development team at the time of submission. We thank the project founder, Daniel Krajzewicz, as well as all past contributors, who are listed in the project's [AUTHORS](https://github.com/eclipse-sumo/sumo/blob/main/AUTHORS) file and version-control history.

# References
