# Multi-Agent Network Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Add 4 communicating uAgents (Orchestrator, Scheduler, Verifier, Coach) with live SVG network graph in the Reasoning Panel.

**Architecture:** 4 Agent instances with real uAgents addresses coordinate via async message passing. A shared async generator bridges events to FastAPI SSE. ReasoningPanel splits into agent graph (left 40%) + log stream (right 60%).

**Tech Stack:** uAgents 0.23.7, FastAPI SSE, React SVG animations, Gemini for coaching tip.

---

### Task 1: backend/agent_network.py

**Files:**
- Create: `backend/agent_network.py`

### Task 2: Add endpoints to main.py

**Files:**
- Modify: `backend/main.py`

### Task 3: Update ReasoningPanel.jsx

**Files:**
- Modify: `frontend/src/components/ReasoningPanel.jsx`

### Task 4: Smoke test

Run backend + frontend, verify agent graph appears.
