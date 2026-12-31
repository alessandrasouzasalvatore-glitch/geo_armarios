# GeoArmários

Aplicação Flask + SQLAlchemy, PostgreSQL na nuvem, Leaflet/OpenStreetMap e MarkerCluster. Dados iniciais reais de BASE e LIS em `seed.json`. Registros sem coordenadas permanecem consultáveis e são identificados como localização pendente. Outras abas da planilha original são resumos, não cadastros independentes.

## Executar

```bash
pip install -r requirements.txt
export ADMIN_USER=admin
export ADMIN_PASSWORD='SUBSTITUA_POR_SENHA_FORTE'
export SECRET_KEY='SUBSTITUA_POR_CHAVE_ALEATORIA_LONGA'
python app.py
```

Acesse http://127.0.0.1:5000 e entre com o usuário configurado. Para produção, defina `DATABASE_URL` com a URL de conexão PostgreSQL do Supabase/Render, `HTTPS_ONLY=1` e execute `gunicorn -w 2 -b 0.0.0.0:$PORT app:app`. Publique em Render com banco PostgreSQL e HTTPS; mantenha as variáveis de ambiente em segredo. Crie o administrador na primeira inicialização. Não use SQLite efêmero em hospedagem.

## Limitações conhecidas

- A aba LIS contém registros sem endereço/coordenadas: aparecem na consulta, mas não no mapa. Geocodificação automática ainda não está implementada.
- Coordenadas da fonte não são verificadas contra o município. Confirme pontos suspeitos antes de usar em campo.
- Importação é upsert por código, não exclusão sincronizada; linhas repetidas na mesma importação geram aviso.
- O sistema guarda campos de BASE e LIS e as respectivas origens; colunas homônimas divergentes exigem política de conciliação antes da operação definitiva.
- Não há provisionamento automático de contas de leitores, recuperação de senha, trilha de auditoria completa ou testes end-to-end de navegador. Endurecimento adicional é necessário antes de produção corporativa.
