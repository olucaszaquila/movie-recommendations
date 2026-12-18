"""Motor de recomendação híbrido (conteúdo + filtragem colaborativa item-item + popularidade).

Este pacote não depende do banco nem do FastAPI: recebe dados simples (DadosRecomendacao,
Interacao) e devolve recomendações. Isso permite testá-lo isoladamente e avaliá-lo offline.
"""
