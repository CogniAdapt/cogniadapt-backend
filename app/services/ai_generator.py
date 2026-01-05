"""
AI Generator Service for CogniAdapt
Handles Azure OpenAI API calls for DAG generation and content creation.
"""

import json
import logging
import uuid
from typing import Optional

from app.core.config import Settings, get_settings
from app.models.course import Edge, GraphData, Node, NodeStatus

logger = logging.getLogger(__name__)


# System prompts for different AI operations
GRAPH_GENERATION_PROMPT = """You are a curriculum architect specializing in breaking down complex topics into learning dependencies.

Your task is to analyze the given topic and create a Directed Acyclic Graph (DAG) of concepts.

RULES:
1. Break the topic into atomic, learnable concepts
2. Identify prerequisite relationships (what must be learned before what)
3. Ensure the graph is acyclic (no circular dependencies)
4. Limit depth based on the learning path mode:
   - "foundation": Max 3 levels deep, focus on core concepts
   - "application": Max 5 levels, include practical applications
   - "mastery": No limit, comprehensive coverage

OUTPUT FORMAT (strict JSON):
{
  "nodes": [
    {"id": "n1", "label": "Concept Name", "description": "Brief explanation", "tier": 1},
    {"id": "n2", "label": "Next Concept", "description": "Brief explanation", "tier": 2}
  ],
  "edges": [
    {"source": "n1", "target": "n2"}
  ]
}

- "tier" indicates depth level (1 = foundational, higher = more advanced)
- "edges" show dependencies: source must be learned before target
- Use simple, clear language in descriptions
- Each concept should be atomic (one idea per node)"""

CONTENT_GENERATION_PROMPT = """You are an expert educator creating adaptive learning content.

Create content for the concept: {concept}
Prerequisites already mastered: {prerequisites}
Accessibility mode: {accessibility_mode}

Structure your response as:
1. HEADING: A clear, engaging title
2. ANALOGY: A relatable real-world analogy
3. CORE_DEFINITION: The essential definition (2-3 sentences)
4. SUMMARY: Key takeaway (1 sentence)

Adapt your language based on accessibility mode:
- "visual": Include spatial/visual descriptions
- "audio_focused": Use conversational, spoken-word style
- "simplified_text": Short sentences, common words

OUTPUT FORMAT (strict JSON):
{
  "heading": "...",
  "analogy": "...",
  "core_definition": "...",
  "summary": "..."
}"""

QUIZ_GRADING_PROMPT = """You are an educational assessment expert.

Concept being tested: {concept}
Correct understanding should include: {expected_understanding}
Student's answer: {student_answer}

Grade the answer:
1. Is the core concept understood? (not just keywords)
2. Are there any misconceptions?
3. What specific feedback would help?

OUTPUT FORMAT (strict JSON):
{
  "passed": true/false,
  "score": 0-100,
  "feedback": "Specific, constructive feedback",
  "misconceptions": ["list of identified misconceptions"],
  "remedial_focus": "What prerequisite concept to review if failed"
}"""


class AIGeneratorService:
    """
    Service for AI-powered content generation using Azure OpenAI.
    Handles graph generation, content creation, and quiz grading.
    """

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.client = None
        self.provider = "mock"  # Track which provider is active: groq, azure_openai, or mock
        self._initialize_client()

    def _initialize_client(self) -> None:
        """
        Initialize the Azure OpenAI or Groq async client.

        Prioritizes Groq if GROQ_API_KEY is set, otherwise falls back to Azure OpenAI.
        """
        # Try Groq first (Guerrilla Stack)
        if self.settings.groq_api_key:
            try:
                from groq import AsyncGroq
                self.client = AsyncGroq(api_key=self.settings.groq_api_key)
                self.provider = "groq"
                logger.info("AI Generator Service initialized with Groq")
                return
            except ImportError:
                logger.warning("Groq library not installed. Install with: pip install groq")
            except Exception as e:
                logger.warning(f"Failed to initialize Groq client: {e}")

        # Fall back to Azure OpenAI if configured
        if self.settings.azure_openai_api_key:
            try:
                from openai import AsyncAzureOpenAI
                self.client = AsyncAzureOpenAI(
                    api_key=self.settings.azure_openai_api_key,
                    api_version=self.settings.azure_openai_api_version,
                    azure_endpoint=self.settings.azure_openai_endpoint,
                )
                self.provider = "azure_openai"
                logger.info("AI Generator Service initialized with Azure OpenAI")
                return
            except ImportError:
                logger.warning("OpenAI library not installed. Install with: pip install openai")
            except Exception as e:
                logger.warning(f"Failed to initialize Azure OpenAI client: {e}")

        # Neither configured - use mock mode
        self.provider = "mock"
        logger.info("AI Generator Service initialized (mock mode - no API keys configured)")

    async def generate_dependency_graph(
        self,
        topic: str,
        learning_path_mode: str = "foundation",
        additional_context: Optional[str] = None,
    ) -> GraphData:
        """
        Generate a knowledge dependency graph for a given topic.

        Args:
            topic: The subject to break down into concepts
            learning_path_mode: Depth of coverage (foundation/application/mastery)
            additional_context: Optional PDF/document content for context

        Returns:
            GraphData containing nodes and edges of the knowledge graph
        """
        logger.info(f"Generating dependency graph for topic: {topic}")

        # Use Groq API if available
        if self.provider == "groq" and self.client:
            try:
                user_prompt = f"Topic: {topic}\nLearning Path: {learning_path_mode}"
                if additional_context:
                    user_prompt += f"\n\nAdditional Context:\n{additional_context[:4000]}"

                response = await self.client.chat.completions.create(
                    model="llama3-70b-8192",
                    messages=[
                        {"role": "system", "content": GRAPH_GENERATION_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7,
                    max_tokens=2000,
                    response_format={"type": "json_object"}
                )

                result = json.loads(response.choices[0].message.content)
                return self._parse_graph_response(result)

            except Exception as e:
                logger.error(f"Groq API call failed: {e}, falling back to mock")
                return self._generate_mock_graph(topic, learning_path_mode)

        # Use Azure OpenAI if available
        if self.provider == "azure_openai" and self.client:
            try:
                user_prompt = f"Topic: {topic}\nLearning Path: {learning_path_mode}"
                if additional_context:
                    user_prompt += f"\n\nAdditional Context:\n{additional_context[:4000]}"

                response = await self.client.chat.completions.create(
                    model=self.settings.azure_openai_deployment_name,
                    messages=[
                        {"role": "system", "content": GRAPH_GENERATION_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    temperature=0.7,
                    max_tokens=2000,
                    response_format={"type": "json_object"}
                )

                result = json.loads(response.choices[0].message.content)
                return self._parse_graph_response(result)

            except Exception as e:
                logger.error(f"Azure OpenAI API call failed: {e}, falling back to mock")
                return self._generate_mock_graph(topic, learning_path_mode)

        # MOCK RESPONSE for development/demo (no API keys configured)
        return self._generate_mock_graph(topic, learning_path_mode)

    def _generate_mock_graph(
        self, topic: str, learning_path_mode: str
    ) -> GraphData:
        """
        Generate a mock DAG for development and testing.

        This creates a realistic-looking graph structure that demonstrates
        the concept hierarchy without requiring an API call.
        """
        # Create topic-aware mock data
        topic_lower = topic.lower()

        if "quantum" in topic_lower or "physics" in topic_lower:
            nodes = [
                Node(
                    id="n1",
                    label="Classical Mechanics Basics",
                    description="Understanding motion, forces, and energy in everyday objects",
                    tier=1,
                    status=NodeStatus.UNLOCKED,
                ),
                Node(
                    id="n2",
                    label="Wave-Particle Duality",
                    description="How light and matter exhibit both wave and particle properties",
                    tier=1,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n3",
                    label="Atomic Structure",
                    description="The nucleus, electrons, and energy levels",
                    tier=2,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n4",
                    label="Quantum States",
                    description="Superposition and the probabilistic nature of quantum systems",
                    tier=2,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n5",
                    label="Heisenberg Uncertainty",
                    description="The fundamental limit on measuring position and momentum",
                    tier=3,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n6",
                    label="Quantum Entanglement",
                    description="Correlated quantum states across distance",
                    tier=3,
                    status=NodeStatus.LOCKED,
                ),
            ]
            edges = [
                Edge(source="n1", target="n3"),
                Edge(source="n2", target="n3"),
                Edge(source="n2", target="n4"),
                Edge(source="n3", target="n4"),
                Edge(source="n4", target="n5"),
                Edge(source="n4", target="n6"),
            ]

        elif "python" in topic_lower or "programming" in topic_lower:
            nodes = [
                Node(
                    id="n1",
                    label="Variables & Data Types",
                    description="Storing and working with different kinds of data",
                    tier=1,
                    status=NodeStatus.UNLOCKED,
                ),
                Node(
                    id="n2",
                    label="Control Flow",
                    description="If statements, loops, and program logic",
                    tier=1,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n3",
                    label="Functions",
                    description="Reusable blocks of code with inputs and outputs",
                    tier=2,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n4",
                    label="Data Structures",
                    description="Lists, dictionaries, and organizing data",
                    tier=2,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n5",
                    label="Object-Oriented Programming",
                    description="Classes, objects, and code organization",
                    tier=3,
                    status=NodeStatus.LOCKED,
                ),
            ]
            edges = [
                Edge(source="n1", target="n2"),
                Edge(source="n1", target="n4"),
                Edge(source="n2", target="n3"),
                Edge(source="n3", target="n5"),
                Edge(source="n4", target="n5"),
            ]

        else:
            # Generic topic structure
            nodes = [
                Node(
                    id="n1",
                    label=f"Introduction to {topic}",
                    description=f"Foundational concepts and terminology of {topic}",
                    tier=1,
                    status=NodeStatus.UNLOCKED,
                ),
                Node(
                    id="n2",
                    label="Core Principles",
                    description="The fundamental rules and theories",
                    tier=1,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n3",
                    label="Key Concepts",
                    description="Essential ideas that build on the basics",
                    tier=2,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n4",
                    label="Practical Applications",
                    description="How these concepts apply in real scenarios",
                    tier=2,
                    status=NodeStatus.LOCKED,
                ),
                Node(
                    id="n5",
                    label="Advanced Topics",
                    description="Deeper exploration for mastery",
                    tier=3,
                    status=NodeStatus.LOCKED,
                ),
            ]
            edges = [
                Edge(source="n1", target="n2"),
                Edge(source="n1", target="n3"),
                Edge(source="n2", target="n3"),
                Edge(source="n3", target="n4"),
                Edge(source="n3", target="n5"),
                Edge(source="n4", target="n5"),
            ]

        # Limit depth based on learning path mode
        if learning_path_mode == "foundation":
            nodes = [n for n in nodes if n.tier <= 3]
            node_ids = {n.id for n in nodes}
            edges = [e for e in edges if e.source in node_ids and e.target in node_ids]

        return GraphData(nodes=nodes, edges=edges)

    def _parse_graph_response(self, api_result: dict) -> GraphData:
        """
        Parse API response JSON into GraphData model.

        Args:
            api_result: Raw JSON from Groq/Azure OpenAI

        Returns:
            GraphData with nodes and edges
        """
        nodes = []
        for node_data in api_result.get("nodes", []):
            nodes.append(Node(
                id=node_data["id"],
                label=node_data["label"],
                description=node_data.get("description", ""),
                tier=node_data.get("tier", 1),
                status=NodeStatus.UNLOCKED if node_data.get("tier", 1) == 1 else NodeStatus.LOCKED
            ))

        edges = []
        for edge_data in api_result.get("edges", []):
            edges.append(Edge(
                source=edge_data["source"],
                target=edge_data["target"]
            ))

        return GraphData(nodes=nodes, edges=edges)

    async def generate_node_content(
        self,
        concept: str,
        prerequisites: list[str],
        accessibility_mode: str = "visual",
    ) -> dict:
        """
        Generate learning content for a specific concept node.

        Args:
            concept: The concept to explain
            prerequisites: List of already-mastered prerequisite concepts
            accessibility_mode: Content format preference

        Returns:
            Dictionary with heading, analogy, core_definition, summary
        """
        logger.info(f"Generating content for concept: {concept}")

        # TODO: Replace with actual Azure OpenAI call
        # prompt = CONTENT_GENERATION_PROMPT.format(
        #     concept=concept,
        #     prerequisites=", ".join(prerequisites) or "None",
        #     accessibility_mode=accessibility_mode
        # )
        #
        # response = await self.client.chat.completions.create(
        #     model=self.settings.azure_openai_deployment_name,
        #     messages=[
        #         {"role": "system", "content": prompt}
        #     ],
        #     temperature=0.7,
        #     max_tokens=1000,
        #     response_format={"type": "json_object"}
        # )
        #
        # return json.loads(response.choices[0].message.content)

        # MOCK RESPONSE
        return {
            "heading": f"Understanding {concept}",
            "analogy": f"Think of {concept} like a building block - each piece connects to form a larger structure.",
            "core_definition": f"{concept} is a fundamental concept that builds upon your previous knowledge. It represents a key milestone in your learning journey.",
            "summary": f"Master {concept} to unlock more advanced topics ahead.",
        }

    async def grade_quiz_answer(
        self,
        concept: str,
        expected_understanding: str,
        student_answer: str,
    ) -> dict:
        """
        Grade a student's quiz answer using AI.

        Args:
            concept: The concept being tested
            expected_understanding: What correct understanding looks like
            student_answer: The student's submitted answer

        Returns:
            Dictionary with passed, score, feedback, misconceptions, remedial_focus
        """
        logger.info(f"Grading quiz for concept: {concept}")

        # TODO: Replace with actual Azure OpenAI call
        # prompt = QUIZ_GRADING_PROMPT.format(
        #     concept=concept,
        #     expected_understanding=expected_understanding,
        #     student_answer=student_answer
        # )
        #
        # response = await self.client.chat.completions.create(
        #     model=self.settings.azure_openai_deployment_name,
        #     messages=[
        #         {"role": "system", "content": prompt}
        #     ],
        #     temperature=0.3,  # Lower temp for more consistent grading
        #     max_tokens=500,
        #     response_format={"type": "json_object"}
        # )
        #
        # return json.loads(response.choices[0].message.content)

        # MOCK RESPONSE - Simple keyword matching for demo
        answer_lower = student_answer.lower()
        concept_words = concept.lower().split()

        # Basic matching logic for demo
        matches = sum(1 for word in concept_words if word in answer_lower)
        score = min(100, (matches / max(len(concept_words), 1)) * 100 + 40)
        passed = score >= 70

        return {
            "passed": passed,
            "score": int(score),
            "feedback": "Great understanding!" if passed else "Review the core concepts and try again.",
            "misconceptions": [] if passed else ["Needs more detail on the main concept"],
            "remedial_focus": None if passed else "Review prerequisite material",
        }


# Dependency injection helper
_ai_service: Optional[AIGeneratorService] = None


def get_ai_generator_service() -> AIGeneratorService:
    """
    FastAPI dependency that returns the AIGeneratorService singleton.
    """
    global _ai_service
    if _ai_service is None:
        settings = get_settings()
        _ai_service = AIGeneratorService(settings)
    return _ai_service
