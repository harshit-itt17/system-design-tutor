# System Design Tutor

A Streamlit application that guides people learning system design: how large systems such as online shops,
chat apps and video platforms stay fast and reliable for millions of users.

It asks a question before teaching, explains topics from an approved book with cited passages, and when a learner
gets something wrong it checks the earlier topics that topic depends on to find the real gap.

## Features

- **Check first, then teach**: each new topic starts with one question, so known material is not re-taught
- **Lessons with sources**: every lesson cites the book passages it came from
- **Mistake diagnosis**: probe questions on earlier topics find the missing one (the root gap)
- **Mastery tracking**: a score per topic, updated after every answer
- **Chat**: ask questions inside a quiz session or on the Chat page, answered from the material
- **Progress and history**: mastery per topic, the topic map, and every past session

## Stack

Python · FastAPI · Streamlit · LangGraph · PostgreSQL + pgvector · Docker Compose

## Status

Work in progress. The application code is being added to this repository.
