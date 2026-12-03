# Imagem base leve
FROM python:3.11-slim

# Diretório de trabalho dentro do container
WORKDIR /app

# Copia e instala dependências primeiro
# (aproveita cache do Docker se requirements não mudar)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Só o pacote da aplicação. `COPY . .` levava junto tudo que estivesse na
# pasta — testes, docker-compose.yml, .devcontainer/ e qualquer arquivo novo —,
# o que torna fácil mandar dado sensível para dentro da imagem sem perceber.
# O .dockerignore barrava o .env, mas depender só dele é frágil: a lista tem
# que ser atualizada a cada arquivo novo, e esquecer disso vaza. Aqui a
# aplicação declara o que entra, não o que fica de fora.
COPY app ./app

# A imagem oficial do Python roda como root. Se a aplicação for comprometida, o
# processo já começa com todo o poder dentro do container: instalar pacote,
# escrever em qualquer caminho, ler o que foi montado. O código fica de dono
# root e só leitura para este usuário — a API não escreve em disco.
RUN useradd --create-home --uid 10001 api
USER api

# Porta que a API vai expor
EXPOSE 8000

# Comando para iniciar o servidor
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]