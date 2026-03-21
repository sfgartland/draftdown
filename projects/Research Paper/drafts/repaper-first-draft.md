---
id: 202603141613
title: "RePaper First Draft"
created: 2026-03-14
updated: 
tags: ["#research-paper"]
author: "Severin Gartland"
abstract: ""
date: 16.03.2026
---

<!-- **Note to reader:** _This is obviously the first attempt at a draft with no revisions made. The details of the writing and its precision is not in a state worthy of feedback, but I would like some feedback on the more general following questions:_ -->

<!-- 1. I've attempted to write a phenomenological description of an everyday example to give an initial motivation to my research question. I might rewrite the specific example (any ideas?), but I wonder if this general idea of a concrete relatable phen. description works well in the thesis format? -->

<!-- 2. Does the logical structure of the table-of-contents and the current body given to it make sense? I'm guessing it is hard to evaluate at this point as the content is not actually there, but some general pointers would be appreciated? -->

<!-- 3. Finally, Does the general formulation of the problem at hand -- I guess only fully treated in the abstract at this moment -- make sense? If not, what makes it unclear? -->


<!-- (Also, the abstract is simply a placeholder for the introduction copied from the Grad. Conf. submission.) -->


## Abstract
<!-- Copied from [[projects/Research Paper/graduate-conference/abstract]]-->
The proliferation of robust packet routing protocols and accompanying infrastructure has brought about an immense technological shift. Differing from the one-to-many television and radio broadcasting technology, packet routing technologies have enabled the establishment of an _inter_-net: a network of networks allowing for bidirectional many-to-many communication -- a network that has become so intertwined into modern forms of life that it is hard to conceive of what life would be without it. In his attempt to rethink the question of technology and its constitutive role for experience in _Technics and Time_ (1994,1996,2001), Bernard Stiegler focuses on television and radio's capacity to synchronize consciousness on a mass scale. The topology of the internet complicates the imposition of a singular _now_ upon the network's participants. Stiegler touches upon the emergence of packet routing networks. However, like the technology at his time of writing, Stiegler's treatment remains nascent. Because it lacks a central synchronizing ticker, the internet allows for the simultaneous side-by-side existence of multiple _now_s. That is, a partial _spatializing_ of time. This paper will work out the complex temporal structures that emerge from this partial spatialization and investigate its integration in the broader technical system within which consciousness is embedded.

\newpage

## Introduction

_(Introduction to be added)_

## 1. Why the inter-net(work) | Why Stiegler

### 1.1 The ever-present network

#### Description of the current state of affairs

One hand on the brick wall, my weight on my left foot, and my right left swinging swinging from high up front to far out back. I repeat the motion of the other side before I press a button on a device on my wrist, a beep is heard, and I set off running. This little device reappears at different times within the ritual of going for a run, as well as as a tool enframing the ritual as a whole. It will give me live feedback on my body's reaction to its own exertion through a variety of physio-metrics, it will give me live directions to keep me en-route, and it will notify me anytime a friend messages me or if Über's algorithm thinks I will be likely to need a taxi ride. But not only does it reappear throughout the ritual, this device and the technical system within which it is enmeshed frames the ritual of cardio-vascular exercise as a whole.

The initial beep from my wrist signals that the activity has properly started: it is being recorded. From then on, a variety of sensors generates a stream of bits correlating to a series of physiological conditions of my body and its position in space. A stream that is eventually processed, transmitted, and distributed to series of devices including my personal electronic devices, data-centers spread across the globe, and my friends smartphones. This process of generation, processing, and distribution partakes in making the ritual of running _what it is_.

In processing and distributing this data through social networks, the ritual of running takes on if not a constantly social character, at least a para-social character -- through this technological mediation, my physical isolation on the trial is augmented into a quasi-social event.^[here it is kinda interesting that it only becomes so in the past, not in the present necessarily.] Further, my relation to self and my body is augmented by the physio-metric measurements correlating with my subjective sense of my own body. My sense of fatigue is correlated with hearth rate zones describing my current level of exertion and hearth rate variability describing my body's cumulated fatigue, augmenting this inner sense and giving it a new meaning.

A host of technologies are involved in this technological regime: global positioning systems, optical hearth rate sensors, Bluetooth, digital mapping, etc. But one central technology without crucial to the integration of many of these technologies is the robust distribution of information. On the non-local scale, this distribution is carried out through what we in the vernacular call _the internet_. Constituting a global network, the internet allows information to flow from my wrist to a set of data-centers and back to my devices and the devices of anyone who takes an interest in my cardio-vascular health -- augmenting the world.

In the decades since its inception, the internet has penetrated close to all arenas of modern life -- running being only one example. There is hardly an aspect of experience that is not augmented by the internet. Navigating one's environment, communication with those near and far, work, leisure, etc., are all integrated into a broad technical system enabled by the capacity for information dissemination enabled by the internet.


#### Fundamentals of the internet and their origin

Tracing its origin back to American defense research institutions, the internet finds its origins in attempts to create decentralized networks connecting already existing networks at important institutions capable of resisting nuclear attacks that could take nodes out of the network. This _network of networks_ properly came into its modern form with the switchover from older protocols to the TCP/IP protocol stack still dominating the network today. These protocols route packets of data through a trust based system. A device partition its data up into packets containing up to 11680 1s and 0s of data as well as metadata such as sender and receiver addresses. Transmitted from the sender, this packet is entrusted to the other nodes on the network to pass it along so that it makes its way to its destination in an as efficient manner as possible. This job of routing is left up to the other nodes in the network, and coordinated without any singular central coordinating node. Rather, the routing is organized into a series of zones, some containing smaller zones within and all maintaining an overview of how to route packages to addresses spread across the whole network. It is in this sense that the internet is often called a _network of networks_, as its name alludes to: an _inter_-net(work). This inter-net connects the local network found in most domestic homes, networks maintained by cell providers covering most of the inhabited areas of the globe, private networks run by data-center providers, etc. -- allowing all of these disparate networks to exchange data through a set of robust packet routing protocols upon which more specialized protocols can be based.


#### The singular and augmenting network of networks

As a network of network based on a set of protocols so abstract^[Correct word to use here?] that they are capable of transmitting virtually any kind of data, this inter-net takes on a _singular_ character; a the internet does not remain the abstract concept of a network of inter-connected networks. Rather, the inter-net becomes _the_ network of networks -- a network to rule all other digital networks. This fact is what is contained in preferring the use of the determinate article when we discuss _the_ internet. It is not one among many, but rather a singular globe spanning network capable of routing packet's containing arbitrary digital data to recipients where-ever one choose. That is, _the_ inter-net(work) is a concrete capacity to send any digitizable payload anywhere within any connected network. It is this singular and interoperable characteristic that has resulted in its capacity for augmenting experience -- as the description of running above outlines -- that far outstrips most other technologies. This paradigm-generative capacity comes through this singular network of networks establishment of a new environment of what Gilbert Simondon called concretion: the process whereby technological components and systems become functionally integrated.

The french philosopher Bernard Stiegler integrates Simondon's idea of concretion into a wider post-structuralist and phenomenological account of the co-constitution of humans and their technology. Building on the Derridian notion of _différance_, the anthropology of André Leroi-Gourhan, and Simondon's philosophy of technology, Stiegler elevates technology understood as organized inorganic matter from a mere instrumental tool used by the human, to the condition constituting the human as human. Based in this understanding of the human essence as a default, only constitutable through a defer to the technology through which it engages with its world. Such a comprehensive philosophy of technology makes Stiegler's framework ideal for analyzing the world-augmenting role of the internet laid out above. However, besides some scattered reflections that do not exceed side-tracks to his main argument, Stiegler does not afford the internet and its packet routing technology a central role in his narrative. Rather, based in the idea of an originary essential default covered up through technics, Stiegler reinterprets both the history of philosophy through its forgetting of the question of technics, and gives a general re-reading of history in a broader sense. This re-reading culminates in Stiegler's interpretation modern broadcast media such as radio and television. This lack of attention payed to the internet can be first and foremost be explained by timing. Stiegler published the last volume of this three volume (theoretical) magnum opus _Technics and Time_ in 2001 -- right as the internet became a truly global network.^[I should add in a short section or lengthy footnote here where I give a condensed argument for going with Stiegler over the post-phenomenological/Idhean school of thought based on ontological commitments] ^[Similarly, I should expand on the extend to which I will build on Yuk Hui. I will be able to bracket much of his work (on the ext. of dig. obj.) since I am focusing on the topology of the network and not the data structures that are transmitted along it. For this bracketing to work, I will have to argue for the validity of this form-content separation in light of Stiegler.]

Integrate: As will become evident, Stiegler's theoretical framework will not only prove useful in analyzing the internet, but the internet -- as will become evident -- will also prove to challenge the specifics of Stiegler's framework, forcing us to push it onwards. Specifically, the tendency of packet routing technology to spatialize its own temporality opposes Stigler's treatment of other mnemo-technologies (radio and television) as large synchronization mechanisms affecting mass consciousness.

### 1.2 General introduction to the philosophy of Stiegler

**An idea here would be to use Stiegler's intial discussion of the emergence of the human being to introduce the basic ideas of this theory, then further support the novelty of the internet by trying to bridge the account to the current experience of the internet**

To be written:

Here I will need to cover:
1. the general idea of no human essence, and the question being a matter of **deferral between the who and the what**.

2. The Simondonian notion of **concretion** and to an extend **individuation** (important for my treatment of the internet as concrete and singular).

3. I should treat Stiegler's reading of the transcendental **imagination** (because it is important for his ideas of broadcast technologies)

4. Small point, but I should also mention **the distinction between technology and _mnemo_-technology**.

<!--
``` markdown
### 1.2 General introduction to the philosophy of Stiegler

To grasp the internet’s capacity to augment and condition modern experience, one must first understand the foundational co-implication of the human and the technical. Bernard Stiegler constructs his philosophy upon the premise of an originary default: the human being possesses no innate essence or natural qualities. Borrowing from the myth of Epimetheus, who forgot to distribute a defining trait to humanity, Stiegler argues that humans survive only by adopting artificial prostheses. Consequently, human evolution is not strictly biological but *epiphylogenetic*—it occurs through the accumulation and transmission of technical objects. Human consciousness and technical artifacts are thus bound in a transductive relationship. The essence of the human is a constant deferral—a *différance*—between the *who* (the human subject) and the *what* (the technical object). The *who* invents the *what*, but just as crucially, the *what* invents the *who*. There is no interiority of the subject without the exteriority of the technical prosthesis that conditions it.

This process of mutual invention is structurally tied to what Gilbert Simondon termed *concretion* and *individuation*. In the technical realm, *concretion* describes the evolutionary trajectory of technical objects. An abstract technical object consists of isolated, independent components; through concretion, these components become functionally integrated, interdependent, and synergetic, forming a unified technical milieu—a concept vital for understanding the internet as a singular, interoperable network of networks. Parallel to this technical evolution is psycho-social *individuation*: the ongoing process by which the "I" (the psychological individual) and the "We" (the collective) co-constitute one another. Crucially, for Stiegler, this individuation is never direct; it is always mediated by the pre-individual technical milieu. The *what* serves as the material substrate through which the *I* and the *We* individuate together.

Because interiority is always technologically conditioned, Stiegler radically re-reads the phenomenological tradition, specifically regarding the *transcendental imagination*. Where Kant and Husserl posited the synthesis of time and imagination as an internal cognitive faculty, Stiegler argues that this synthesis is invariably supported by "tertiary retentions"—externalized, material memories stored in objects. The imagination is therefore not a purely subjective priori, but is fundamentally shaped by the technical conditions of its time. When tertiary retentions are industrialized—as seen in Stiegler's critique of broadcast media like radio and television—they possess the power to synchronize the transcendental imagination on a mass scale. By universally standardizing the temporal flow of experience, these technologies synthesize the time of consciousness for the masses, flattening singular individuation into a synchronized, hyper-industrialized consciousness. 

However, to understand the unique augmenting power of digital networks, a crucial distinction must be drawn between general *technology* and *mnemo-technology*. For Stiegler, all technology functions as memory; a simple flint tool inherently stores and transmits the gesture of its maker. Yet, *mnemo-technologies*—ranging from alphabetic writing to photography, phonography, and ultimately digital packet-routing networks—are distinctly characterized by their specific intent to record, store, and transmit memory flows. They are not merely tools that accidentally carry memory; they are apparatuses explicitly designed to capture and distribute the very material of consciousness and experience. It is within this specific lineage of mnemo-technologies that the internet operates, though, as will be shown, its decentralized architecture and spatialization of temporality fundamentally complicate Stiegler's paradigm of mass temporal synchronization.
```
-->

### 1.3 Section conclusion: technical conditioning of experience


## 2. Technical description

### 2.1 Stiegler's conception of broadcasting mnemo-technics

### 2.2 Internet topology: from one-to-many synchronicity to many-to-many spatialization

### 2.3 Section conclusion: complex/crumpled temporality

##  3. Time: part-space/part-time

### 3.1 Expand the structural differences between space and time

### 3.2 Spatialized time remains temporal: the non-reduction

### 3.3 Competing tendencies: de-centralized spatializing and centralizing temporalizing

## 4. Conclusion



To be integrated: (copied from TT1 reading notes)

The evolution of technical consciosuness is not a rupture with life or nature, that is, it is not a difference from life, rather it is a differance within life itself. **I think I can use this quote and idea to argue for the significance of the internet in comparison to other technologies. I.e. the internet is a emergence of a new mode of differance from before, and as such reconstitutes our relation to the world. I could argue that global networks like these can be seen as pre-dating the internet, but it comes into its own with the internet (e.g. the establishment of news-agencies). However, the internet is unique in its efficacy. There is also a way to argue for it augmenting nature in here, i.e. it augments how we relate to time and space in the first place and how we relate to it.**
> "Nature must be understood differently, and the greatest vigilance with respect to oppositions is calledfor-even if-and nothing is more difficult-the contestation ofoppositions must not eliminate the genetics ofdifferences. How is the evolution of techniques to be imagined without a play, without a degree of latitude-a precise degree, however minute-in the general behavioral stereotypes that implement the instinct of conservation? Leroi-Gourhan himself said as·much in conceding awkwardly that "individual intelligence ... certainly plays some role" in the morphogenesis of stereotypes. A distinction should perhaps be made here between anticipation for survival and anticipation qua the production of difference, or qua the productive repetition of a divergence. There is certainly a kind of "privative" form of anticipation. But this is only possible to the extent that the possibility of an anticipation in the full sense of the term is already opened up (as productive of difference, as "differance differed and deferred," as a rupture in life in general qua differance, but not with life), a possibility that is opened however minutely, in a darkness as black as one will, but that is already the possibility of a divergence and therefore something of a projection of a "symbolic" type rather than of a type of "survival behavior."" (Stiegler, 1998, p. 161)



Stiegler ties technics and language tightly together which allows him to directly tie Derrida's notion of differance back to technics through language. Relating to the notion of concrete language, Stiegler argues that any sequential step of doing something has a generalizing feature (just like any sign) and therefore is already linguistic because it allows for generalization by its combinatory rules. Now they might be very simple, like the flint-nipping of early humans, or become highly complex (e.g. like the internet). (p. 167-8)

Idea: is the idea of concepts as schematisizng themselves in time, i.e. of equating them with temporal structures, saying that concepts are inherent to the speaking/writing and of certain ways of remembering?


Could I say that that the notion of differance of differance and Simondon's notion of concretion and indviduation is sort of the same, marking rather tow distinctive appoaches to the same problem of understanding the process of namely "individuation" and collectivity?
