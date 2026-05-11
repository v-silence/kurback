import React, { useEffect, useMemo, useState } from "react";

const API_URL = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

const emptyAuthForm = { username: "", email: "", password: "", passwordConfirm: "" };
const emptyPostForm = {
  title: "",
  excerpt: "",
  content: "",
  cover_url: "",
  cover_image: null,
  status: "published",
};

function App() {
  const [token, setToken] = useState(localStorage.getItem("accessToken") || "");
  const [me, setMe] = useState(null);
  const [posts, setPosts] = useState([]);
  const [myPosts, setMyPosts] = useState([]);
  const [authors, setAuthors] = useState([]);
  const [selectedPost, setSelectedPost] = useState(null);
  const [message, setMessage] = useState("");
  const [authForm, setAuthForm] = useState(emptyAuthForm);
  const [postForm, setPostForm] = useState(emptyPostForm);
  const [search, setSearch] = useState("");
  const [feedMode, setFeedMode] = useState("all");
  const [profileTab, setProfileTab] = useState("posts");
  const [comment, setComment] = useState("");
  const [replyingTo, setReplyingTo] = useState(null);
  const [replyText, setReplyText] = useState("");
  const [view, setView] = useState("feed");

  const authHeaders = useMemo(() => {
    return token ? { Authorization: `Bearer ${token}` } : {};
  }, [token]);

  useEffect(() => {
    loadPosts();
    loadAuthors();
  }, []);

  useEffect(() => {
    if (token) {
      loadMe(token);
      loadMyPosts(profileTab);
      loadAuthors();
    } else {
      setMe(null);
      setMyPosts([]);
    }
  }, [token]);

  async function request(path, options = {}) {
    const isFormData = options.body instanceof FormData;
    const headers = {
      ...(isFormData ? {} : { "Content-Type": "application/json" }),
      ...(options.headers || {}),
    };

    const response = await fetch(`${API_URL}${path}`, {
      ...options,
      headers,
    });
    const data = response.status === 204 ? null : await response.json();
    if (!response.ok) {
      const details = data ? JSON.stringify(data) : response.statusText;
      throw new Error(details);
    }
    return data;
  }

  function unpackList(data) {
    return data.results || data;
  }

  function postCover(post) {
    return post.cover_image_url || post.cover_url || "";
  }

  function authorByUsername(username) {
    return authors.find((author) => author.username === username);
  }

  async function loadPosts(nextMode = feedMode, nextSearch = search) {
    try {
      if (nextMode === "following" && !token) {
        setPosts([]);
        setMessage("Для ленты подписок нужно войти.");
        return;
      }
      const params = new URLSearchParams();
      if (nextSearch.trim()) {
        params.set("search", nextSearch.trim());
      }
      const endpoint = nextMode === "following" ? "/posts/following/" : "/posts/";
      const data = await request(`${endpoint}${params.toString() ? `?${params}` : ""}`, { headers: authHeaders });
      setPosts(unpackList(data));
      setFeedMode(nextMode);
    } catch (error) {
      setMessage(`Не удалось загрузить публикации: ${error.message}`);
    }
  }

  async function loadMyPosts(nextTab = profileTab) {
    if (!token) return;
    try {
      const endpoint = nextTab === "drafts" ? "/posts/drafts/" : "/posts/my/";
      const data = await request(endpoint, { headers: authHeaders });
      setMyPosts(unpackList(data));
      setProfileTab(nextTab);
    } catch (error) {
      setMessage(`Не удалось загрузить ваши публикации: ${error.message}`);
    }
  }

  async function loadAuthors() {
    try {
      const data = await request("/authors/", { headers: authHeaders });
      setAuthors(unpackList(data));
    } catch (error) {
      setMessage(`Не удалось загрузить авторов: ${error.message}`);
    }
  }

  async function loadMe(accessToken) {
    try {
      const data = await request("/auth/me/", { headers: { Authorization: `Bearer ${accessToken}` } });
      setMe(data);
    } catch {
      logout();
    }
  }

  async function register(event) {
    event.preventDefault();
    try {
      await request("/auth/register/", {
        method: "POST",
        body: JSON.stringify({
          username: authForm.username,
          email: authForm.email,
          password: authForm.password,
          password_confirm: authForm.passwordConfirm,
        }),
      });
      setMessage("Регистрация выполнена. Теперь можно войти.");
    } catch (error) {
      setMessage(`Ошибка регистрации: ${error.message}`);
    }
  }

  async function login(event) {
    event.preventDefault();
    try {
      const data = await request("/auth/token/", {
        method: "POST",
        body: JSON.stringify({ username: authForm.username, password: authForm.password }),
      });
      localStorage.setItem("accessToken", data.access);
      localStorage.setItem("refreshToken", data.refresh);
      setToken(data.access);
      setMessage("Вход выполнен.");
    } catch (error) {
      setMessage(`Ошибка входа: ${error.message}`);
    }
  }

  function logout() {
    localStorage.removeItem("accessToken");
    localStorage.removeItem("refreshToken");
    setToken("");
    setMe(null);
    setMyPosts([]);
    setMessage("Вы вышли из аккаунта.");
  }

  async function createPost(event) {
    event.preventDefault();
    if (!token) {
      setMessage("Для создания публикации нужно войти.");
      return;
    }

    const body = new FormData();
    body.append("title", postForm.title);
    body.append("excerpt", postForm.excerpt);
    body.append("content", postForm.content);
    body.append("cover_url", postForm.cover_url);
    body.append("status", postForm.status);
    if (postForm.cover_image) {
      body.append("cover_image", postForm.cover_image);
    }

    try {
      await request("/posts/", {
        method: "POST",
        headers: authHeaders,
        body,
      });
      setPostForm(emptyPostForm);
      setMessage(postForm.status === "draft" ? "Черновик сохранен в профиле." : "Публикация создана.");
      await loadPosts();
      await loadMyPosts(postForm.status === "draft" ? "drafts" : "posts");
      setView(postForm.status === "draft" ? "auth" : "feed");
    } catch (error) {
      setMessage(`Ошибка создания публикации: ${error.message}`);
    }
  }

  async function openPost(slug) {
    try {
      const data = await request(`/posts/${slug}/`, { headers: authHeaders });
      setSelectedPost(data);
      setReplyingTo(null);
      setView("post");
    } catch (error) {
      setMessage(`Не удалось открыть публикацию: ${error.message}`);
    }
  }

  async function publishPost(slug) {
    try {
      await request(`/posts/${slug}/publish/`, { method: "POST", headers: authHeaders });
      setMessage("Черновик опубликован.");
      await loadMyPosts(profileTab);
      await loadPosts();
    } catch (error) {
      setMessage(`Не удалось опубликовать черновик: ${error.message}`);
    }
  }

  async function toggleLike(slug) {
    try {
      await request(`/posts/${slug}/like/`, { method: "POST", headers: authHeaders });
      await openPost(slug);
      await loadPosts();
    } catch (error) {
      setMessage(`Нужно войти или произошла ошибка: ${error.message}`);
    }
  }

  async function toggleFavorite(slug) {
    try {
      await request(`/posts/${slug}/favorite/`, { method: "POST", headers: authHeaders });
      await openPost(slug);
    } catch (error) {
      setMessage(`Нужно войти или произошла ошибка: ${error.message}`);
    }
  }

  async function toggleFollow(username) {
    if (!token) {
      setMessage("Для подписки нужно войти.");
      return;
    }
    try {
      await request(`/authors/${username}/follow/`, { method: "POST", headers: authHeaders });
      await loadAuthors();
      await loadPosts();
      if (selectedPost) {
        await openPost(selectedPost.slug);
      }
    } catch (error) {
      setMessage(`Не удалось изменить подписку: ${error.message}`);
    }
  }

  async function addComment(event, parentId = null) {
    event.preventDefault();
    if (!selectedPost) return;
    const text = parentId ? replyText : comment;
    if (!text.trim()) return;

    const body = { post_id: selectedPost.id, text };
    if (parentId) {
      body.parent_id = parentId;
    }

    try {
      await request("/comments/", {
        method: "POST",
        headers: authHeaders,
        body: JSON.stringify(body),
      });
      if (parentId) {
        setReplyText("");
        setReplyingTo(null);
      } else {
        setComment("");
      }
      await openPost(selectedPost.slug);
    } catch (error) {
      setMessage(`Ошибка комментария: ${error.message}`);
    }
  }

  async function toggleCommentLike(commentId) {
    if (!selectedPost) return;
    try {
      await request(`/comments/${commentId}/like/`, { method: "POST", headers: authHeaders });
      await openPost(selectedPost.slug);
    } catch (error) {
      setMessage(`Нужно войти или произошла ошибка: ${error.message}`);
    }
  }

  function renderPostCard(post, options = {}) {
    const cover = postCover(post);
    return (
      <article className="post-card" key={post.id} onClick={() => openPost(post.slug)}>
        {cover && <img className="post-cover" src={cover} alt="" />}
        <div className="post-meta">
          <span>{post.author.username}</span>
          <span>{post.status === "draft" ? "Черновик" : "Опубликовано"}</span>
          <span>{post.views_count} просмотров</span>
          <span>{post.likes_count} лайков</span>
        </div>
        <h2>{post.title}</h2>
        <p>{post.excerpt || post.content?.slice(0, 140)}</p>
        <div className="tags">
          {post.tags.map((tag) => <span key={tag.id}>{tag.title}</span>)}
        </div>
        {options.showPublish && post.status === "draft" && (
          <button
            type="button"
            className="card-action"
            onClick={(event) => {
              event.stopPropagation();
              publishPost(post.slug);
            }}
          >
            Опубликовать
          </button>
        )}
      </article>
    );
  }

  function renderAuthorCard(author) {
    const isMe = me?.username === author.username;
    return (
      <div className="author-row" key={author.id}>
        <div>
          <strong>{author.username}</strong>
          <p>{author.bio || "Автор пока не заполнил описание."}</p>
          <span>{author.posts_count} постов · {author.followers_count} подписчиков</span>
        </div>
        {!isMe && (
          <button type="button" onClick={() => toggleFollow(author.username)}>
            {author.is_following ? "Отписаться" : "Подписаться"}
          </button>
        )}
      </div>
    );
  }

  function renderComment(item, level = 0) {
    return (
      <div className={`comment ${level > 0 ? "comment-reply" : ""}`} key={item.id}>
        <div className="comment-body">
          <strong>{item.author.username}</strong>
          <p>{item.text}</p>
          <div className="comment-actions">
            <button type="button" onClick={() => toggleCommentLike(item.id)}>
              {item.is_liked ? "Убрать лайк" : "Лайк"} · {item.likes_count}
            </button>
            {token && (
              <button
                type="button"
                className="secondary-button"
                onClick={() => {
                  setReplyingTo(replyingTo === item.id ? null : item.id);
                  setReplyText("");
                }}
              >
                Ответить
              </button>
            )}
          </div>
          {replyingTo === item.id && (
            <form className="reply-form" onSubmit={(event) => addComment(event, item.id)}>
              <textarea
                value={replyText}
                onChange={(event) => setReplyText(event.target.value)}
                placeholder={`Ответ для ${item.author.username}`}
                required
              />
              <div className="comment-actions">
                <button type="submit">Отправить ответ</button>
                <button type="button" className="secondary-button" onClick={() => setReplyingTo(null)}>
                  Отмена
                </button>
              </div>
            </form>
          )}
        </div>
        {item.replies?.length > 0 && (
          <div className="comment-replies">
            {item.replies.map((reply) => renderComment(reply, level + 1))}
          </div>
        )}
      </div>
    );
  }

  const selectedAuthor = selectedPost ? authorByUsername(selectedPost.author.username) : null;

  return (
    <main>
      <header className="topbar">
        <div>
          <p className="eyebrow">Django REST Framework</p>
          <h1>Blog Platform</h1>
        </div>
        <nav>
          <button className={view === "feed" ? "active" : ""} onClick={() => setView("feed")}>Лента</button>
          <button className={view === "create" ? "active" : ""} onClick={() => setView("create")}>Новая запись</button>
          <button className={view === "auth" ? "active" : ""} onClick={() => setView("auth")}>Профиль</button>
        </nav>
      </header>

      {message && <div className="notice">{message}</div>}

      {view === "feed" && (
        <section className="layout">
          <aside>
            <h2>Лента</h2>
            <form
              className="search-box"
              onSubmit={(event) => {
                event.preventDefault();
                loadPosts(feedMode, search);
              }}
            >
              <input value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Поиск по публикациям" />
              <button type="submit">Найти</button>
            </form>
            <div className="segmented">
              <button className={feedMode === "all" ? "active" : ""} onClick={() => loadPosts("all")}>Все</button>
              <button className={feedMode === "following" ? "active" : ""} onClick={() => loadPosts("following")}>Подписки</button>
            </div>
            <a href={`${API_URL.replace("/api", "")}/api/docs/`} target="_blank" rel="noreferrer">Swagger API</a>
          </aside>
          <div className="post-list">
            {posts.map((post) => renderPostCard(post))}
            {posts.length === 0 && <p className="empty">Публикаций пока нет или ничего не найдено.</p>}
          </div>
        </section>
      )}

      {view === "post" && selectedPost && (
        <section className="reader">
          <button className="link-button" onClick={() => setView("feed")}>Назад к ленте</button>
          <article>
            {postCover(selectedPost) && <img className="detail-cover" src={postCover(selectedPost)} alt="" />}
            <div className="post-meta">
              <span>{selectedPost.author.username}</span>
              <span>{selectedPost.views_count} просмотров</span>
              <span>{selectedPost.status === "draft" ? "Черновик" : "Опубликовано"}</span>
            </div>
            <h2>{selectedPost.title}</h2>
            <p className="lead">{selectedPost.excerpt}</p>
            <div className="content">{selectedPost.content}</div>
            <div className="comment-actions">
              <button onClick={() => toggleLike(selectedPost.slug)}>
                {selectedPost.is_liked ? "Убрать лайк" : "Поставить лайк"} · {selectedPost.likes_count}
              </button>
              <button className="secondary-button" onClick={() => toggleFavorite(selectedPost.slug)}>
                {selectedPost.is_favorite ? "Убрать из избранного" : "В избранное"}
              </button>
              {token && me?.username !== selectedPost.author.username && (
                <button className="secondary-button" onClick={() => toggleFollow(selectedPost.author.username)}>
                  {selectedAuthor?.is_following ? "Отписаться от автора" : "Подписаться на автора"}
                </button>
              )}
            </div>
          </article>
          <section className="comments">
            <h3>Комментарии</h3>
            <div className="comment-thread">
              {selectedPost.comments.map((item) => renderComment(item))}
              {selectedPost.comments.length === 0 && <p className="empty">Комментариев пока нет.</p>}
            </div>
            {token && (
              <form onSubmit={addComment}>
                <textarea value={comment} onChange={(event) => setComment(event.target.value)} placeholder="Ваш комментарий" required />
                <button type="submit">Отправить</button>
              </form>
            )}
          </section>
        </section>
      )}

      {view === "create" && (
        <section className="panel">
          <h2>Создать публикацию</h2>
          <form onSubmit={createPost}>
            <input value={postForm.title} onChange={(event) => setPostForm({ ...postForm, title: event.target.value })} placeholder="Заголовок" required />
            <input value={postForm.excerpt} onChange={(event) => setPostForm({ ...postForm, excerpt: event.target.value })} placeholder="Краткое описание" />
            <textarea value={postForm.content} onChange={(event) => setPostForm({ ...postForm, content: event.target.value })} placeholder="Текст публикации" required />
            <input value={postForm.cover_url} onChange={(event) => setPostForm({ ...postForm, cover_url: event.target.value })} placeholder="Ссылка на обложку" />
            <label className="file-field">
              <span>Загрузить обложку</span>
              <input type="file" accept="image/*" onChange={(event) => setPostForm({ ...postForm, cover_image: event.target.files[0] || null })} />
            </label>
            <select value={postForm.status} onChange={(event) => setPostForm({ ...postForm, status: event.target.value })}>
              <option value="published">Опубликовать</option>
              <option value="draft">Сохранить черновик</option>
            </select>
            <button type="submit">Сохранить</button>
          </form>
        </section>
      )}

      {view === "auth" && (
        <section className="profile-page">
          <section className="auth-grid">
            <div className="panel">
              <h2>Профиль</h2>
              {me ? (
                <>
                  <p>Вы вошли как <strong>{me.username}</strong>.</p>
                  <p>{me.followers_count} подписчиков · {me.following_count} подписок</p>
                  <button onClick={logout}>Выйти</button>
                </>
              ) : (
                <p>Войдите или зарегистрируйтесь, чтобы создавать публикации, черновики и подписываться на авторов.</p>
              )}
            </div>
            <form className="panel" onSubmit={login}>
              <h2>Вход</h2>
              <input value={authForm.username} onChange={(event) => setAuthForm({ ...authForm, username: event.target.value })} placeholder="Логин" required />
              <input type="password" value={authForm.password} onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })} placeholder="Пароль" required />
              <button type="submit">Войти</button>
            </form>
            <form className="panel" onSubmit={register}>
              <h2>Регистрация</h2>
              <input value={authForm.username} onChange={(event) => setAuthForm({ ...authForm, username: event.target.value })} placeholder="Логин" required />
              <input type="email" value={authForm.email} onChange={(event) => setAuthForm({ ...authForm, email: event.target.value })} placeholder="Email" />
              <input type="password" value={authForm.password} onChange={(event) => setAuthForm({ ...authForm, password: event.target.value })} placeholder="Пароль" required />
              <input type="password" value={authForm.passwordConfirm} onChange={(event) => setAuthForm({ ...authForm, passwordConfirm: event.target.value })} placeholder="Повторите пароль" required />
              <button type="submit">Зарегистрироваться</button>
            </form>
          </section>

          {me && (
            <section className="panel">
              <div className="profile-header">
                <h2>Мои публикации</h2>
                <div className="segmented">
                  <button className={profileTab === "posts" ? "active" : ""} onClick={() => loadMyPosts("posts")}>Все мои</button>
                  <button className={profileTab === "drafts" ? "active" : ""} onClick={() => loadMyPosts("drafts")}>Черновики</button>
                  <button
                    className={profileTab === "authors" ? "active" : ""}
                    onClick={() => {
                      setProfileTab("authors");
                      loadAuthors();
                    }}
                  >
                    Авторы
                  </button>
                </div>
              </div>
              {profileTab === "authors" ? (
                <div className="author-list">
                  {authors.map((author) => renderAuthorCard(author))}
                </div>
              ) : (
                <div className="post-list compact-list">
                  {myPosts.map((post) => renderPostCard(post, { showPublish: profileTab === "drafts" }))}
                  {myPosts.length === 0 && <p className="empty">Здесь пока пусто.</p>}
                </div>
              )}
            </section>
          )}
        </section>
      )}
    </main>
  );
}

export default App;
