# Render — implantação experimental

Use o repositório `sosthenis/paper-orchestra`, branch `main`, runtime Docker, contexto raiz e Dockerfile `br/Dockerfile`. Comece no plano gratuito para testar a interface; a geração pode exigir mais memória e recursos.

Configure em Environment (nunca no Git):
- PAPERBR_ACCESS_TOKEN: chave aleatória de pelo menos 32 caracteres, exclusiva desta aplicação.
- PAPERBR_ENABLE_GENERATION: 0 inicialmente. Alterar para 1 somente após testar e configurar limites de gasto junto ao provedor.
- GEMINI_API_KEY ou OPENAI_API_KEY (conforme modelos); SEMANTIC_SCHOLAR_API_KEY se necessário.
- PAPERBR_WRITER_MODEL e PAPERBR_REFLECTION_MODEL: identificadores compatíveis com o motor.

A aplicação bloqueia acesso hospedado sem chave configurada. Uma chave compartilhada não oferece identidades individuais. As quotas de execução são locais ao processo: uma simultânea e duas por janela móvel de 24h, reiniciadas com o processo. Timeout de 30 minutos. Não há teto financeiro garantido; estabeleça quotas no provedor de IA. O plano gratuito pode não suportar a geração completa.

Docker executa como usuário sem privilégios, mas não constitui sandbox completo para código/LaTeX gerado. Não disponibilize para usuários não confiáveis. Não use materiais confidenciais. O build e a geração ainda precisam de testes de integração.
