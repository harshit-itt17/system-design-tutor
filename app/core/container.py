"""Composition root: builds every service once and wires dependencies by hand (no globals elsewhere)."""

from dataclasses import dataclass
from pathlib import Path

from langgraph.checkpoint.base import BaseCheckpointSaver

from app.agents.chat_agent import ChatAgent
from app.agents.content_agent import ContentAgent
from app.agents.diagnoser_agent import DiagnoserAgent
from app.agents.orchestrator import Orchestrator
from app.agents.planner_agent import PlannerAgent
from app.agents.quizzer_agent import QuizzerAgent
from app.config.settings import Settings
from app.constants.tutoring import MASTERY_THRESHOLD
from app.core.background import TaskQueue
from app.core.database import Database
from app.graph.tutor_graph import TutorAgents, build_tutor_graph
from app.model_factory.embeddings.base import EmbeddingModel
from app.model_factory.llm.base import LanguageModel
from app.services.chat_service import ChatService
from app.services.content_service import ContentService
from app.services.curriculum_service import CurriculumService
from app.services.learner_service import LearnerService
from app.services.library_service import LibraryService
from app.services.mastery_model import MasteryModel
from app.services.question_service import QuestionService
from app.services.tutoring_service import TutoringService


@dataclass
class Container:
    settings: Settings
    database: Database
    llm: LanguageModel
    embedding_model: EmbeddingModel
    content: ContentService
    library: LibraryService
    curriculum: CurriculumService
    questions: QuestionService
    learners: LearnerService
    tutoring: TutoringService
    chat: ChatService
    agents: TutorAgents
    queues: tuple[TaskQueue, ...]
    """Background work: shut down when the app stops."""


def build_container(
    settings: Settings,
    database: Database,
    llm: LanguageModel,
    embedding_model: EmbeddingModel,
    checkpointer: BaseCheckpointSaver,
    book_queue: TaskQueue,
    question_queue: TaskQueue,
) -> Container:
    content = ContentService(database, embedding_model)
    curriculum = CurriculumService(database)
    library = LibraryService(database, content, curriculum, Path(settings.data_dir) / "books", book_queue)
    questions = QuestionService(database)
    learners = LearnerService(database, MasteryModel())
    agents = TutorAgents(
        orchestrator=Orchestrator(),
        planner=PlannerAgent(learners, curriculum, MASTERY_THRESHOLD),
        content=ContentAgent(llm, content, curriculum, learners),
        quizzer=QuizzerAgent(questions, learners, curriculum, llm, content, question_queue),
        diagnoser=DiagnoserAgent(curriculum, learners),
    )
    graph = build_tutor_graph(agents, checkpointer)
    tutoring = TutoringService(database, graph, learners)
    chat = ChatService(database, learners, ChatAgent(llm, content, learners))
    return Container(
        settings=settings,
        database=database,
        llm=llm,
        embedding_model=embedding_model,
        content=content,
        library=library,
        curriculum=curriculum,
        questions=questions,
        learners=learners,
        tutoring=tutoring,
        chat=chat,
        agents=agents,
        queues=(book_queue, question_queue),
    )
