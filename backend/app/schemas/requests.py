from pydantic import BaseModel, Field


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=200)
    password: str = Field(min_length=8, max_length=200)


class Question(BaseModel):
    question: str = Field(min_length=2, max_length=2000)


class Trace(BaseModel):
    trace: str = Field(min_length=5, max_length=50_000)


class Change(BaseModel):
    path: str
    old: str = Field(max_length=50_000)
    new: str = Field(max_length=50_000)


class GitHubRepo(BaseModel):
    url: str = Field(max_length=300)


class Suggest(BaseModel):
    symbol: str
    problem: str = Field(max_length=4000)
