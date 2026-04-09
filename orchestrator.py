from agents.clustering_agent import ClusteringAgent
from agents.ideation_agent import IdeationAgent
from agents.ingestion_agent import IngestionAgent
from agents.strategy_agent import StrategyAgent
from memory.vector_store import ingest_vectors


class Orchestrator:
    def run(self, product):
        ing = IngestionAgent()
        print("Collecting signals...")
        signals = ing.collect(product)
        if not signals:
            raise RuntimeError(
                "No signals were collected. Check your network access, proxy configuration, and API keys."
            )

        print("Ingesting vectors...")
        ingest_vectors(product)

        print("Identifying problem themes...")
        themes = ClusteringAgent().process(product)

        print("Generating content ideas...")
        ideas = IdeationAgent().generate(themes)

        print("Finalizing content strategy...")
        strategies = StrategyAgent().decide(ideas)

        return strategies
