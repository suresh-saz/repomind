# Database schema

SQLite by default, PostgreSQL when `DATABASE_URL` is set. Vectors live in Qdrant, one collection per repository.

## users
| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| email | VARCHAR(200) | unique |
| password_hash | VARCHAR(300) |  |

## repos
| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| owner_id | INTEGER | references users.id |
| name | VARCHAR(200) |  |
| status | VARCHAR(20) |  |
| detail | JSON |  |

## chunks
| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| repo_id | INTEGER | references repos.id |
| symbol | VARCHAR(500) |  |
| text | TEXT |  |

## proposals
| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| repo_id | INTEGER | references repos.id |
| path | VARCHAR(500) |  |
| old | TEXT |  |
| new | TEXT |  |
| diff | TEXT |  |
| tests | JSON |  |
| status | VARCHAR(20) |  |
| result | JSON |  |
| created | DATETIME |  |

## relations
| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| repo_id | INTEGER | references repos.id |
| type | VARCHAR(20) |  |
| source | VARCHAR(500) |  |
| target | VARCHAR(500) |  |
| line | INTEGER |  |
| confidence | VARCHAR(10) |  |

## symbols
| Column | Type | Notes |
|---|---|---|
| id | INTEGER | primary key |
| repo_id | INTEGER | references repos.id |
| name | VARCHAR(500) |  |
| kind | VARCHAR(20) |  |
| path | VARCHAR(500) |  |
| start | INTEGER |  |
| end | INTEGER |  |
| route | VARCHAR(300) |  |
