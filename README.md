# 🔨 LiveBid
### Real-Time Online Auction Platform

<p align="center">
  A modern online auction platform built to make buying, selling, and bidding simple, transparent, and interactive.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/React-Frontend-61DAFB?style=for-the-badge&logo=react&logoColor=black" />
  <img src="https://img.shields.io/badge/Flask-Backend-black?style=for-the-badge&logo=flask" />
  <img src="https://img.shields.io/badge/PostgreSQL-Database-4169E1?style=for-the-badge&logo=postgresql&logoColor=white" />
  <img src="https://img.shields.io/badge/Docker-Containerized-2496ED?style=for-the-badge&logo=docker&logoColor=white" />
</p>

---

## ✨ Overview

**LiveBid** is a full-stack online auction platform that brings buyers and sellers together through a real-time bidding experience.

Users can explore auction listings, participate in live bidding, manage their accounts, and track auction activity. Dedicated seller and administrator functionality makes managing the platform easier and more organized.

Built with a React frontend, Flask backend, PostgreSQL database, and Redis integration, LiveBid focuses on real-time interaction, secure access, and a scalable application architecture.

## 🚀 Key Features

| Feature | Description |
|---|---|
| 🔐 Authentication | User registration, login, email verification and JWT-based authentication |
| 👤 User Profiles | Profile management and account settings |
| 🛍️ Auction Listings | Browse auction listings and view auction details |
| 🔨 Live Bidding | Participate in auctions with real-time bid updates |
| ⚡ Real-Time Communication | Socket.IO integration for live interactions |
| 📊 Admin Dashboard | Monitor platform activity and manage users |
| 🏷️ Role-Based Access | Separate buyer, seller and administrator permissions |
| 📧 Email Integration | SMTP-based email notifications |
| 🐳 Docker Support | Containerized application setup using Docker Compose |

## 🛠️ Tech Stack

<p align="center">
  <img src="https://skillicons.dev/icons?i=react,vite,python,flask,postgres,redis,docker,nginx,git" />
</p>

| Component | Technology |
|---|---|
| Frontend | React, Vite, JavaScript |
| Backend | Python, Flask |
| Database | PostgreSQL |
| Data / Caching Services | Redis |
| Real-Time | Socket.IO |
| Authentication | JWT |
| Web Server | Nginx |
| Containerization | Docker & Docker Compose |

## 🏗️ Architecture

```mermaid
flowchart TD
    A[User Browser] --> B[Nginx]
    B --> C[React Frontend]
    B --> D[Flask Backend]
    D --> E[(PostgreSQL)]
    D --> F[(Redis)]
    D <--> G[Socket.IO]
```

## 📸 Screenshots

Screenshots of the application will be added here as the interface is finalized.

| Application | Preview |
|---|---|
| Home Page | Coming Soon |
| Auction Details | Coming Soon |
| Buyer / Seller Dashboard | Coming Soon |
| Admin Dashboard | Coming Soon |

## ⚙️ Getting Started

### Prerequisites

- [Git](https://git-scm.com/)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/)

### 1. Clone the repository

```bash
git clone <YOUR_GITHUB_REPOSITORY_URL>
cd LiveBid
```

### 2. Configure environment variables

Create your local `.env` file:

**Windows PowerShell**
```powershell
Copy-Item .env.example .env
```

Update the values in `.env` before starting the application.

- Configure strong application secrets.
- Set your PostgreSQL credentials.
- Ensure `DATABASE_URL` uses the same PostgreSQL password.
- Configure SMTP credentials if email functionality is required.

**Never commit your `.env` file or expose application secrets.**

### 3. Build the application

```bash
docker compose build
```

### 4. Start all services

```bash
docker compose up -d
```

### 5. Open LiveBid

Visit:

**http://localhost:8080**

### 6. Check running containers

```bash
docker compose ps
```

### 7. Stop the application

```bash
docker compose down
```

> **Note:** Docker volumes preserve database data and uploaded files. Avoid `docker compose down -v` unless you intentionally want to delete that data.

## 🧪 Testing

### Backend

Run from the `backend` directory with the project's Python dependencies installed:

```bash
python -m pytest -q
```

### Frontend

Run from the `frontend` directory:

```bash
npm ci
npm run build
```

## 📁 Project Structure

```text
LiveBid/
│
├── backend/
│   ├── app/
│   │   ├── auth/
│   │   ├── admin/
│   │   ├── models/
│   │   └── ...
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt
│
├── frontend/
│   ├── src/
│   ├── Dockerfile
│   └── package.json
│
├── nginx/
│   └── nginx.conf
│
├── docker-compose.yml
├── .env.example
├── .dockerignore
└── README.md
```

## 🗺️ Roadmap

- [ ] Anti-sniping auction protection
- [ ] Automatic / proxy bidding
- [ ] Advanced admin analytics
- [ ] Payment gateway integration
- [ ] UI/UX refinements
- [ ] Production deployment

## 🔒 Security

LiveBid uses authentication, role-based access control, and environment-based configuration.

For production deployment, additional security configuration such as HTTPS, secure cookies, production secrets, and appropriate email settings is required.

## 👨‍💻 Development

LiveBid is an actively developed project. Features and improvements are being added as development progresses.

---

<p align="center">
  <b>LiveBid — Every Bid Counts.</b>
  <br/>
  Built with ❤️ using React, Flask and PostgreSQL.
</p>