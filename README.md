# MESHFORGE
A dedicated embedded Linux appliance that is to make hardware clusters what a router is to networks — you plug it in, and the network just works.
Introduction & Background

A dedicated embedded Linux appliance that is to make hardware clusters what a router is to networks — you plug it in, and the network just works.
MeshForge is a proposed open source software platform that enables makers, students, and embedded systems developers to visually map heterogeneous hardware clusters — Raspberry Pi, ESP32, Arduino, and Linux PCs — and automatically orchestrate workloads across them based on device capabilities and communication latency.
No existing tool solves this problem. Current IoT platforms such as Node-RED, ESPHome, and Home Assistant route messages between devices but none of them route work. MeshForge fills this gap by providing a drag-and-drop topology canvas, a YAML workflow format, an automatic task routing engine, and a code generation and deployment pipeline in one integrated tool.
This proposal covers a focused one-month research and proof-of-concept sprint with the goal of validating the core technical assumptions and producing a working end-to-end demonstration before committing to full development.



Problem Statement
A maker with a Raspberry Pi, two ESP32 boards, and an Arduino on their workbench faces the following friction every time they build a multi-device project:
Manually deciding which device should run which task, without any systematic capability matching
Writing separate, incompatible codebases for each device type
Manually configuring communication between devices — MQTT topics, Serial baud rates, I2C addresses
Rewiring everything by hand when one device fails or is replaced
No visibility into which device is overloaded, which is idle, or where the latency bottleneck is
This problem becomes exponentially worse as the device count grows beyond three. The result is that most maker multi-device projects stall at the wiring and configuration stage before reaching their intended functionality.
Node-RED routes messages. ESPHome compiles firmware for a single device at a time. THiNX manages OTA updates. None of them routes work across mixed hardware, model communication latency, or auto-generate code for multiple device types simultaneously. This gap is real and currently unsolved.


Proposed Solution
MeshForge is a PC-based software application with four integrated components.
3.1  Visual topology canvas
Built on a fork of Node-RED (Apache 2.0 license), the canvas allows users to drag hardware device nodes onto a workspace and connect them with typed edges. Each device node stores its capability profile. Each edge stores its transport type — Ethernet, MQTT over WiFi, USB Serial, I2C, SPI, ESP-NOW, or Fiber — and displays a live latency estimate based on measured real-world RTT data.
3.2  Workflow engine
Users upload a simple YAML file describing their pipeline — what tasks need to run and what capabilities each task requires. The routing engine scores every device against every task, accounting for capability match, current load, and link latency, then produces an optimised task-to-device assignment.
3.3  Code generation and build pipeline
Given the topology and task assignments, MeshForge generates ready-to-deploy code for each device. This includes ESPHome YAML for ESP32 nodes compiled via the ESPHome CLI as a subprocess, Arduino .ino files compiled inside Docker containers using arduino-cli following the THiNX MIT-licensed build pattern, and systemd service files for Linux and Pi nodes.
3.4  Deployment layer
A one-click deploy pushes compiled firmware and configuration to each device — SSH for Linux nodes, OTA for ESP32, USB Serial for Arduino. Live deployment logs stream to the frontend panel in real time.

