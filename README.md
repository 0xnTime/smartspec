# SmartSpec

Plataforma de gestão de requisitos de software. O projeto é composto por uma API backend em **FastAPI (Python)**, um frontend em **JavaScript/HTML servido por Nginx**, banco de dados **PostgreSQL** e armazenamento de arquivos **MinIO** toda a stack é feita via **Docker Compose**.

---

## Pré-requisitos

A forma recomendada de rodar o projeto localmente é via Docker. Você precisa de:

- **Docker** 
- **Docker Compose**
- **Make** opcional, mas recomendado para facilidade de subir o ambiente.

---

## Instalação e execução

### 1. Clonar o repositório

```bash
git clone <url-do-repositorio>
cd smartspec
```

### 2. Configurar variáveis de ambiente

Copie o arquivo de exemplo. Os valores padrão já funcionam para desenvolvimento local não é necessário alterar nada para subir o ambiente, isso será para versões futuras.

```bash
cp .env.example .env
```

### 3. Subir a stack completa

```bash
make up
```

Esse comando equivale a `docker compose up -d --build`. Ao iniciar, o container do backend automaticamente:

1. Aguarda o banco de dados ficar disponível;
2. Aplica as migrações via alembic;
3. Executa o seed no banco de dados.;
4. Inicia o servidor da API.

### 4. Acessar a aplicação

| Serviço          | URL                       |
| ---------------- | ------------------------- |
| Frontend (login) | http://localhost:8080     |
| API (backend)    | http://localhost:8000     |
| Console do MinIO | http://localhost:9001     |
| PostgreSQL       | `localhost:5432`          |

Abra **http://localhost:8080** no navegador e faça login com uma das credenciais de teste listadas abaixo.

## Credenciais de teste

O script de seed cria a empresa de demonstração **LabWare Solutions** com os usuários simulados abaixo. **A senha é a mesma para todos:**

```
Senha: password123
```

| Nome                  | E-mail (login)        | Perfil / Papel        |
| --------------------- | --------------------- | --------------------- |
| Ana Gestora           | `ana@labware.dev`     | Administradora (admin) |
| Bruno Analista        | `bruno@labware.dev`   | Analista (analyst)    |
| Carla Desenvolvedora  | `carla@labware.dev`   | Desenvolvedora (developer) |
| Felipe Novato         | `felipe@labware.dev`  | Novato (novice)       |
| Daniel Cliente        | `daniel@cliente.com`  | Cliente (client)      |
| Eduardo Cliente       | `eduardo@cliente.com` | Cliente (client)      |

> Os papéis são atribuídos por projeto. O seed também cria três projetos de exemplo com requisitos e membros associados.

### Outras credenciais do ambiente local

| Serviço                     | Usuário      | Senha        |
| --------------------------- | ------------ | ------------ |
| PostgreSQL                  | `postgres`   | `postgres`   |
| MinIO (API e Console)       | `minioadmin` | `minioadmin` |

---

## Testes

```bash
make test
```

A suíte de testes do backend usa um banco SQLite em memória, isolado por teste, e não depende dos serviços em execução.
