# Homeschool Planner on AWS ECS Fargate

This is a recent project that I enjoyed working on where I built a homeschool planner. This was quite personal to me as I also homeschool. The biggest daily struggles were keeping track of what each of the children needs to do each day and across the week. Paper lists get lost, and the client wanted something they could check on their phone or laptop at any time. So I built a small homeschool planner and used it as my ECS project.

I have since developed it into **version 2**, a full application for a group of homeschooling families. Parents log in with a code sent to their email, each family has its own private planner, and everyone shares a calendar.

The app is containerised with Docker, runs on AWS ECS Fargate behind an Application Load Balancer, stores its data in Amazon RDS PostgreSQL, and is served over HTTPS on my own domain. All of the infrastructure is written in Terraform and deployed through GitHub Actions, with no AWS keys stored anywhere.

**Live site:** https://tm.labs.farhanatasneem.co.uk
**Health check:** https://tm.labs.farhanatasneem.co.uk/health returns `{"status":"ok"}`

> The site is invite-only, and I switch it off when I'm not using it to save money, so the links may not load. The screenshots below show it running.


![Homeschool Planner - Today page](docs/screenshots/v2-today.png)

---

## Contents

- [The Big Four](#the-big-four)
- [Architecture](#architecture)
- [What's new in version 2](#whats-new-in-version-2)
- [Features](#features)
- [Tech stack](#tech-stack)
- [Project structure](#project-structure)
- [Running it locally](#running-it-locally)
- [Manual build (ClickOps)](#manual-build-clickops)
- [Infrastructure (Terraform)](#infrastructure-terraform)
- [CI/CD pipelines](#cicd-pipelines)
- [Keeping the data through a destroy](#keeping-the-data-through-a-destroy)
- [Monitoring](#monitoring)
- [Security](#security)
- [Challenges and what I learned](#challenges-and-what-i-learned)
- [Known trade-offs](#known-trade-offs)
- [Future improvements](#future-improvements)

---

## The Big Four

### 1. What is this app?

A homeschool planner. It shows each child's tasks for the day and the week, and tasks can be ticked off as they're done.

- It's built for a group of homeschooling parents. Two parents can share one family.
- **Today page:** every child's tasks for today, each with a tick box.
- **Week page:** one child's whole week, with a progress count such as "5 of 26 tasks done this week".
- **Calendar:** month and year views, with events for the whole group or just one family.
- Parents add and edit their own children, tasks and events.
- Ticks are saved in a Postgres database, so they show on any device and survive restarts, redeploys and even a full destroy.
- `/health` returns `{"status":"ok"}` so the load balancer can check the app is alive.
- People log in with a code sent to their email, and only see their own family.

### 2. Why did I choose it?

It solves a real problem the client has. With four children at different stages, they had no single place to track what each one should do each day. 

### 3. Why ECS, and not a VM or Vercel/Netlify?

ECS Fargate runs my container without me managing any servers, and AWS gives me the private networking and security my database needs. Vercel and Netlify are built for front ends, and a VM would make me look after the server myself.

| Option | What I'd have to do | Why I didn't choose it |
|---|---|---|
| VM (EC2) | Patch the OS, set up the web server, restart the app if it crashes | Too much server maintenance, and no automatic replacement if the app dies |
| Vercel / Netlify | Very little; they're mostly for front ends and small functions | No control over private subnets or security groups for my Postgres database |
| **ECS Fargate (chosen)** | Give AWS a container image and a task definition | No servers to manage, plus full AWS networking and security |

**What ECS gives me:**

- **Self-healing:** it checks `/health` through the load balancer and replaces a container that stops responding.
- **Safe deploys:** rolling updates start the new version before stopping the old one, so the site stays up.
- **Security:** the database sits in private subnets, only the ECS security group can reach it on port 5432, and the password comes from Secrets Manager, never from the code.
- **Production practice:** containers, an ALB with HTTPS, Terraform and CI/CD pipelines are how real teams deploy.

**The honest trade-off:** ECS plus a load balancer and RDS costs more than a free hosting tier. For a project that prepares me for DevOps work, that's worth it, and I tear it down when it isn't needed.

### 4. How many users?

Version 1 had one user. Version 2 is built for around 50 mothers in my homeschooling group. So far I have tested it with two accounts in separate families, and the next step is a small trial with a few parents.

**What I added for 50 families:**

- Logins, so each parent signs in with their own email.
- Separate data per family, so no one sees another family's children.
- Alarms and a dashboard, so I know if something goes wrong.

**What stayed the same:**

- One small Fargate task and the smallest RDS database (`db.t4g.micro`). 50 families is still light traffic, so I'm not paying for capacity I don't use.

**What I would add if it grew:**

- More containers when busy, using ECS auto scaling on CPU.
- A bigger database or a read replica, only if usage grew a lot.

**How I know it's working:**

| Deploy pipeline health check passed | Target group shows the task as healthy |
|---|---|
| ![Deploy summary](docs/screenshots/pipeline-deploy-summary.png) | ![Target healthy](docs/screenshots/tf-03-target-healthy.png) |

## Architecture

![Architecture diagram](docs/architecture.png)

> This diagram shows version 1. Version 2 adds Cognito, SES, SNS, CloudWatch alarms and Grafana Cloud, which are described below.

**How a request reaches the app:**

1. The browser looks up `tm.labs.farhanatasneem.co.uk`. My main domain is on Cloudflare, which hands the `labs.` subdomain over to a Route 53 hosted zone using NS records.
2. Route 53 has an alias record that points `tm.` at the Application Load Balancer.
3. The ALB listens on port 443 using an ACM certificate, which Terraform creates and validates through Route 53. Any request on port 80 is redirected to HTTPS.
4. The ALB forwards the request to the ECS Fargate task on port 8080, and uses `/health` to check the task is healthy.
5. The task reads from and writes to RDS PostgreSQL, which sits in a private subnet with no route to the internet.

**How logging in works:**

1. A parent types in their email address. If they have been invited, the app asks **Amazon Cognito** to send a code.
2. Cognito sends the code through **Amazon SES** from `planner@labs.farhanatasneem.co.uk`.
3. The parent types in the code, and the app checks it with Cognito.
4. The app creates a session that lasts 30 days, and finds which family they belong to. From then on, every query is limited to that family.

**Two Terraform layers:**

| Layer | Folder | Contains | Lifetime |
|---|---|---|---|
| Bootstrap | `infra/bootstrap/` | S3 state bucket, GitHub OIDC provider and role, ECR repository, Cognito user accounts, email DNS records, logs, alert emails, Grafana access | Created once and never destroyed |
| Infra | `infra/` | VPC, subnets, ALB, ACM, ECS, RDS, security groups, Route 53 record, CloudWatch alarms | Created by Deploy, removed by Destroy |

I split the infrastructure into two layers so that I can destroy the expensive parts whenever I want without losing anything important. The state file, the Docker images, the user accounts and the role that GitHub Actions uses all live in the bootstrap layer, so after a destroy the deploy pipeline can still rebuild everything straight away.

---

## What's new in version 2

| | Version 1 | Version 2 |
|---|---|---|
| Who can use it | Anyone with the link | Invited parents, with a code sent by email |
| Families | One set of demo children | Each family has its own private planner |
| Tasks | Fixed in the code | Added, edited and deleted in the app |
| Calendar | None | Month and year views, shared or private events |
| After a destroy | The database was wiped | The data is saved and restored |
| Deploys | Started by a push | Started by hand, so a push can't cost money |
| Monitoring | Logs only | Alarms by email and a Grafana dashboard |

Ticked tasks on the new Today page:

![Today page with ticked tasks](docs/screenshots/v2-today-ticked.png)

---

## Features

- **Login with an emailed code:** invite-only, with no passwords, using Amazon Cognito and SES
- **Families:** both parents can log in, and each family only sees its own children and tasks
- **People page:** the organiser can invite and remove people
- **Calendar:** month and year views, with events for the whole group or just your own family
- **Today page:** today's events and every child's tasks, with tick boxes
- **Week view:** one child's whole week, day by day, with buttons for earlier and later weeks
- **Editing:** add, change and delete children and tasks. A task can repeat every week on chosen days, or happen once on a date
- Ticks are saved in Postgres, so they survive a redeploy or a container restart
- Each child has their own colour, and each day of the week has its own colour, all from one palette set at the top of `style.css`
- After ticking a task, the page returns to the same child or day instead of jumping to the top
- `/health` endpoint returning exactly `{"status":"ok"}`

**Inviting someone and logging in**

| 1. The organiser invites a parent | 2. The parent enters their email |
|---|---|
| ![Invite form](docs/screenshots/v2-invite.png) | ![Login page](docs/screenshots/v2-login.png) |

| 3. A code arrives by email | 4. They type it in |
|---|---|
| ![Login code email](docs/screenshots/v2-login-email.png) | ![Code page](docs/screenshots/v2-login-code.png) |

**Editing children and tasks**

| Edit a child | Add a task, every week or just once |
|---|---|
| ![Edit child](docs/screenshots/v2-edit-child.png) | ![Add a task](docs/screenshots/v2-add-task.png) |

**Calendar**

| Events in the month | The whole year |
|---|---|
| ![Events list](docs/screenshots/v2-calendar-events.png) | ![Year view](docs/screenshots/v2-calendar-year.png) |

**Private events stay private.** Both screenshots show January. The first family added a dentist appointment on the 22nd for "Just my family", in orange. A second family sees the purple group events, but not the appointment:

| First family | Second family |
|---|---|
| ![Calendar for the first family](docs/screenshots/v2-calendar-month.png) | ![Calendar for the second family](docs/screenshots/v2-calendar-other-family.png) |

---

## Tech stack

| Area | Tools |
|---|---|
| App | Python 3.11, Flask, gunicorn, psycopg 3, boto3 |
| Database | PostgreSQL 17 (Docker locally, Amazon RDS in AWS), Alembic migrations |
| Container | Multi-stage Dockerfile, distroless non-root runtime image |
| AWS | VPC, ALB, ECS Fargate, ECR, RDS, ACM, Route 53, Secrets Manager, Cognito, SES, SNS, CloudWatch, SSM Parameter Store, IAM, S3 |
| Monitoring | CloudWatch alarms and logs, Grafana Cloud |
| Infrastructure as code | Terraform with modules, S3 remote backend with native state locking |
| CI/CD | GitHub Actions with OIDC (no stored AWS keys), tflint, Checkov |
| DNS | Cloudflare (main domain) and Route 53 (subdomain) |

---

## Project structure

```
.
├── app/
│   ├── app.py              # Today, Week and /health pages, and ticking tasks
│   ├── auth.py             # Login, logout, inviting people, privacy checks
│   ├── cognito.py          # Calls to Amazon Cognito
│   ├── editing.py          # Adding, editing and deleting children and tasks
│   ├── events.py           # Calendar and events
│   ├── dates.py            # Date helpers
│   ├── db.py               # Database connection, demo data, queries
│   ├── alembic.ini         # Alembic settings
│   ├── migrations/         # Database changes, one file per change
│   ├── requirements.txt
│   ├── templates/          # HTML pages
│   └── static/style.css
├── Dockerfile              # Multi-stage build, distroless, non-root
├── .dockerignore
├── infra/
│   ├── bootstrap/          # State bucket, OIDC role, ECR, Cognito, monitoring (kept permanently)
│   ├── modules/
│   │   ├── vpc/            # VPC, 2 public + 2 private subnets, IGW, route tables
│   │   ├── acm/            # Certificate and DNS validation records
│   │   ├── alb/            # Load balancer, target group, listeners, ALB SG
│   │   ├── rds/            # Postgres, subnet group, DB SG
│   │   ├── ecs/            # Cluster, task definition, service, tasks SG, IAM, logs
│   │   ├── alarms/         # CloudWatch alarms
│   │   └── ecr/            # Repository and lifecycle policy (used by bootstrap)
│   ├── main.tf             # Wires the modules together
│   ├── variables.tf
│   ├── outputs.tf
│   ├── provider.tf
│   └── backend.tf          # S3 backend with use_lockfile
├── .github/workflows/
│   ├── app.yml             # Build and push the image
│   ├── plan.yml            # Checks and plan on pull requests
│   ├── deploy.yml          # Apply and health check
│   └── destroy.yml         # Manual teardown
├── grafana/
│   └── dashboard.json      # Import this into Grafana
└── docs/
    ├── architecture.png
    └── screenshots/
```

---

## Running it locally

**You will need:** Docker and Python 3.11.

1. Create a `.env` file in the project root. It is git-ignored, so it never gets committed. Do not put quotes around the values.

   ```
   POSTGRES_USER=planner
   POSTGRES_PASSWORD=choose-a-password
   POSTGRES_DB=planner
   DB_HOST=localhost
   DB_PORT=5432
   DB_NAME=planner
   DB_USER=planner
   DB_PASSWORD=choose-a-password
   COGNITO_USER_POOL_ID=from-the-bootstrap-terraform-output
   COGNITO_CLIENT_ID=from-the-bootstrap-terraform-output
   ORGANISER_EMAIL=your-email
   ```

2. Start Postgres in Docker:

   ```bash
   docker run -d --name planner-db --env-file .env -p 5432:5432 postgres:17
   ```

3. Run the app with Python:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r app/requirements.txt
   cd app
   python -m flask --app app run --port 8080
   ```

4. Or build and run it as a container:

   ```bash
   docker build -t homeschool-planner .
   docker run --rm -p 8080:8080 --env-file .env -e DB_HOST=host.docker.internal homeschool-planner
   ```

5. Open http://localhost:8080, and check http://localhost:8080/health.

The app runs any new database migrations each time it starts, and loads the demo data if the database is empty.

**Changing the database:** create a new migration from the `app/` folder, write the SQL in the file it creates, then restart the app. Never edit a migration that has already been deployed.

```bash
alembic revision -m "add families table"
```

These are from version 1:

| `/health` working locally | Docker image built (27 MB) and running with gunicorn |
|---|---|
| ![Local health check](docs/screenshots/manual-01-local-health.png) | ![Docker build and run](docs/screenshots/manual-02-docker-run.png) |

---

## Manual build (ClickOps)

This is how I built version 1. Before writing any Terraform, I built the whole stack by hand in the AWS console to understand how each piece fits together. These screenshots show each stage of that build. Once it was working, I tore it all down and rebuilt it with Terraform.

**1. Pushed the image to ECR, tagged with the commit SHA**

![ECR image tagged with commit SHA](docs/screenshots/manual-03-ecr-image.png)

**2. Created a custom VPC with two public and two private subnets across two availability zones**

![VPC resource map](docs/screenshots/manual-04-vpc-resource-map.png)

**3. Created the security group chain**

| ALB: HTTP and HTTPS from the internet | Tasks: port 8080 from the ALB only | Database: port 5432 from the tasks only |
|---|---|---|
| ![ALB security group](docs/screenshots/manual-05-alb-sg.png) | ![Tasks security group](docs/screenshots/manual-06-tasks-sg.png) | ![Database security group](docs/screenshots/manual-07-db-sg.png) |

**4. Created RDS, the ECS cluster, task definition and service, and the load balancer. The target group showed the task as healthy**

![Target group healthy](docs/screenshots/manual-08-target-healthy.png)

**5. Added the ACM certificate and the Route 53 record, then confirmed HTTPS and the redirect**

| ACM certificate for tm.labs.farhanatasneem.co.uk | Connection is secure |
|---|---|
| ![Certificate](docs/screenshots/manual-09-certificate.png) | ![Connection secure](docs/screenshots/manual-11-app-secure.png) |

`/health` over HTTPS returning `{"status":"ok"}`, and HTTP returning `301 Moved Permanently` to HTTPS:

![HTTPS health check and 301 redirect](docs/screenshots/manual-10-https-redirect.png)

---

## Infrastructure (Terraform)

- **Modules** for each part (VPC, ACM, ALB, RDS, ECS, ECR and alarms), wired together in `infra/main.tf`
- **Remote state** in S3, encrypted, with **native S3 locking** (`use_lockfile = true`), so no DynamoDB table is needed
- **Custom VPC** (`10.0.0.0/16`) across two availability zones, with public subnets for the load balancer and tasks, and private subnets for the database
- **HTTPS** with an ACM certificate that Terraform creates and validates through Route 53
- The **ECS service** uses a deployment circuit breaker with automatic rollback, and Terraform waits until the service is stable before it finishes

Before writing any Terraform, I deployed the whole stack by hand in the AWS console (ClickOps), checked it worked, and then tore it down. Doing it by hand first showed me how the pieces depend on each other, for example that the task needs an execution role that can read the secret, and that the database needs an initial database name. When I wrote the Terraform afterwards, I knew what every resource was for.

**Terraform build evidence**

| First `terraform apply` complete, with the app URL output | VPC created by Terraform |
|---|---|
| ![Apply output](docs/screenshots/tf-02-apply-output.png) | ![VPC created](docs/screenshots/tf-01-vpc.png) |

| Certificate created by Terraform | Live site over HTTPS |
|---|---|
| ![Terraform certificate](docs/screenshots/tf-04-certificate.png) | ![Connection secure](docs/screenshots/tf-05-connection-secure.png) |

---

## CI/CD pipelines

Every pipeline signs in to AWS using **GitHub OIDC**, so there are no AWS access keys stored in GitHub. The IAM role only trusts this repository's `main` branch and its pull requests.

| Pipeline | Trigger | What it does |
|---|---|---|
| **App** (`app.yml`) | Push to `main` that changes `app/` or the `Dockerfile`; manual | Builds the image and pushes it to ECR, tagged with the short commit SHA |
| **Plan** (`plan.yml`) | Pull request that changes `infra/`; manual | Runs `fmt`, `validate`, `tflint`, a Checkov security scan and `terraform plan`, and shows the results in the job summary |
| **Deploy** (`deploy.yml`) | Manual only, so a push can never start a paid deployment | Finds the newest database snapshot, runs the checks, plans and applies, then calls `/health` up to 10 times and **fails the pipeline if the app is not healthy** |
| **Destroy** (`destroy.yml`) | Manual only, and you must type `DESTROY` | Saves a final database snapshot, destroys the infra layer and leaves the bootstrap layer alone |

**All four pipelines in the Actions tab**

![All workflow runs](docs/screenshots/pipeline-all-runs.png)

**App pipeline: build and push the image**

| Steps | Job summary showing the pushed image tag |
|---|---|
| ![App pipeline](docs/screenshots/pipeline-app.png) | ![App pipeline summary](docs/screenshots/pipeline-app-summary.png) |

**Plan pipeline: checks, Checkov scan and plan on a pull request**

![Plan pipeline on a pull request](docs/screenshots/pipeline-plan.png)

**Deploy pipeline: apply and health check**

| Steps, including the health check | Job summary showing the image, URL and health result |
|---|---|
| ![Deploy pipeline](docs/screenshots/pipeline-deploy.png) | ![Deploy pipeline summary](docs/screenshots/pipeline-deploy-summary.png) |

After running the destroy pipeline, I ran Deploy by hand to rebuild the whole infra layer from scratch. It completed in about 9 minutes, with the health check passing:

![Redeploy after destroy](docs/screenshots/pipeline-redeploy.png)

**Destroy pipeline: protected by a typed confirmation**

| Typing anything other than DESTROY stops the run, and nothing is deleted | Typing DESTROY tears down the infra layer |
|---|---|
| ![Destroy guard](docs/screenshots/pipeline-destroy-guard.png) | ![Destroy pipeline](docs/screenshots/pipeline-destroy.png) |

---

## Keeping the data through a destroy

I destroy the expensive parts of this project whenever I'm not using them. In version 1 that also wiped the database, which isn't acceptable once real families are using it.

1. **Destroy** makes RDS save a final snapshot before it deletes the database. Each snapshot gets a unique name, because AWS rejects a name that already exists.
2. **Deploy** looks for the newest snapshot and passes it to Terraform, which restores the new database from it. If there isn't one, the database starts empty.
3. Terraform ignores later changes to the snapshot name, so a normal deploy can never replace a running database.
4. User accounts live in Cognito, in the bootstrap layer, so they are never destroyed.

I tested this by ticking some tasks, destroying everything, deploying again and checking that the same tasks were still ticked.

**Changing the tables safely:** Alembic runs any new database changes when the app starts, each inside a transaction. If a change fails, it is undone and the existing data is left as it was.

---

## Monitoring

CloudWatch collects the metrics and logs and sends the alerts. Grafana Cloud displays them on one dashboard.

**Grafana dashboard**

![Grafana overview](docs/screenshots/v2-grafana-overview.png)

| Tasks, events and logins | App and database |
|---|---|
| ![Activity](docs/screenshots/v2-grafana-activity.png) | ![CPU, memory and connections](docs/screenshots/v2-grafana-resources.png) |

The activity charts are counted from the app's own log lines, such as "Task added". The logs contain no names, email addresses or task details.

**Alarms that email me**

| Alarm | When it goes off |
|---|---|
| `planner-app-down` | No healthy containers for 5 minutes |
| `planner-errors` | 5 or more server errors in 5 minutes |
| `planner-database-storage` | Less than 2 GB of storage left |
| `planner-high-cpu` | CPU above 80% for 15 minutes |

| All four alarms | Email when the app came back up |
|---|---|
| ![CloudWatch alarms](docs/screenshots/v2-alarms.png) | ![Alarm email](docs/screenshots/v2-alarm-email.png) |

The alarms are destroyed with the app, so they don't go off while it's switched off on purpose. The logs and the alert settings stay in the bootstrap layer.

---

## Security

- **No hardcoded secrets.** RDS generates the database password and stores it in **Secrets Manager**. ECS injects it into the container when it starts, and the task's execution role can only read that one secret.
- **No AWS keys in GitHub.** OIDC gives each pipeline run short-lived credentials that last one hour.
- **Security group chain:** internet to ALB on 80/443, ALB to tasks on 8080 only, and tasks to database on 5432 only. Each layer only accepts traffic from the one before it.
- **Private database:** RDS is not publicly accessible, and its subnets have no route to the internet.
- **Hardened container:** a distroless image with no shell or package manager, running as a non-root user.
- **ECR:** immutable tags and scan on push.
- **TLS 1.3** security policy on the HTTPS listener, and plain HTTP redirects to HTTPS.
- **Login:** accounts are invite-only and there are no passwords to steal. Codes are limited to five tries, and five requests every 15 minutes. The login page gives the same answer whether or not an email address has been invited.
- **Family privacy:** every query for children, tasks and private events is limited to the logged-in user's family, so changing a number in the address bar can't reveal another family's data.
- **Sessions:** cookies can't be read by scripts and are only sent over HTTPS on the live site. The database only stores a hash of each one.
- **Task role:** the app can only add and remove users in its own Cognito user pool.
- **Grafana:** reads CloudWatch through a read-only IAM role that needs my own external ID, so there are no AWS keys to share. It can only read this app's logs.

---

## Challenges and what I learned

**1. The `labs.` subdomain returned NXDOMAIN.**
I had not created the Route 53 hosted zone or added its NS records in Cloudflare, so nothing on the internet knew where `labs.farhanatasneem.co.uk` lived. Creating the zone and adding its four name servers to Cloudflare as NS records fixed it. I learned how one DNS provider can hand a subdomain over to another.

**2. My GitHub token could not push workflow files.**
The push was rejected because my personal access token was missing the `workflow` scope, which GitHub requires for anything in `.github/workflows`. I created a new token with that scope and cleared the old one from my keychain.

**3. Quotes in `.env` caused a password error locally.**
I had put quotes around the password in `.env`. Docker kept the quotes as part of the password but my app did not, so the passwords did not match. I removed the quotes and recreated the database container and its volume, because Postgres only sets the password the first time the volume is created.

**4. The system Python ran instead of my virtual environment.**
Flask could not find my packages because the wrong Python was running. Activating `.venv` and running Flask with `python -m flask` made sure the right Python was used.

**5. A security group name cannot be changed.**
During ClickOps I made a typo and named a security group `planner-tasks-dg`. AWS does not let you rename a security group, so the typo stayed for the rest of the manual build (you can see it in the tasks security group screenshot in the Manual build section). In Terraform, every name is built from one `project_name` variable, so a typo like this can't creep in. Now I double-check names before I create resources.

**6. The database password was sent as the secret's ARN.**
In the ECS task definition, I set `DB_PASSWORD` using "Value" instead of "ValueFrom", so the container received the ARN text instead of the real password. Switching to ValueFrom told ECS to fetch the actual value from Secrets Manager.

**7. The default execution role could not read the secret.**
The console automatically picked `ecsTaskExecutionRole`, which did not have permission to read my database secret, so the task could not start. In Terraform I created my own execution role with permission to read only that one secret.

**8. `database "planner" does not exist`.**
When I created RDS in the console, I did not set an initial database name, so only the default `postgres` database existed. In Terraform I set `db_name = "planner"` so the database is created with the instance.

**9. DNS caching hid a working record.**
Route 53 was correct, but my laptop and browser had cached the old "not found" answer for `tm`. I confirmed the record was right by querying the AWS name server directly with `dig`, then cleared my Mac's DNS cache. The terminal below shows the "Could not resolve host" errors, the `dig` check, the cache flush, and then `/health` working:

![DNS troubleshooting](docs/screenshots/manual-10-https-redirect.png)

**10. Ticking a task jumped the page back to the top.**
After each tick the app redirects back to the page, which always loaded at the top. I fixed it with page anchors: each child's card has an id like `#child-3`, and the redirect goes to that anchor, so the page lands back on the same card.

**11. GitHub Actions could not assume the AWS role.**
The OIDC sign-in failed because the `sub` claim did not match my trust policy. My repository uses GitHub's newer ID-based format, which includes the owner and repository IDs. I added a temporary step to print the token's claims, then updated the trust policy to match the exact format.

**12. The destroy pipeline failed before it started.**
The confirmation step ran before the code was checked out, but the job's default working directory was `infra`, which did not exist yet. Setting that step to run in the base folder fixed it.

![Destroy pipeline working directory error](docs/screenshots/challenge-destroy-error.png)

Then it failed again because a few lines had been pasted twice, leaving a stray `exit 1`. Reading the full step log showed exactly which lines were running.

**13. A README edit cost me $42.69.**
I destroyed the project on 4 December. On 7 December I pushed a commit called "edit readme", which also removed one empty file from the `app/` folder. That was enough to start the App pipeline, and when it finished it triggered the Deploy pipeline, which rebuilt everything. It ran for 16 days before I noticed the bill. The charges listed by service led me to the project, and the Actions history showed what had started it. I made the Deploy pipeline manual only and set up a budget alert. I learned to check what can trigger a deployment, not just how to run one.

**14. Destroying the project wiped the database.**
Terraform was set to skip the final snapshot, so every destroy lost the data. I changed it to save a snapshot and restore the newest one on the next deploy.

**15. The app could create tables, but not change them.**
Version 1 used `CREATE TABLE IF NOT EXISTS`, which does nothing if the table is already there. Adding a column would have worked on a new database and broken a restored one. I moved to Alembic, so each change is a numbered file that runs once.

**16. A login code went to the junk folder.**
My domain had only just started sending email, so one provider didn't trust it. I added DMARC and SPF records and a custom "mail from" address, which help other providers check that the emails are really from me.

---

## Known trade-offs

The plan pipeline runs Checkov in soft-fail mode, so findings are reported but do not block the build. These are deliberate choices to keep a demo project low-cost:

| Finding | Why I accepted it | What production would do |
|---|---|---|
| RDS is single-AZ | Halves the cost for a demo | Multi-AZ with a standby |
| No deletion protection | So the destroy pipeline can tear everything down. A final snapshot is saved first and restored on the next deploy | Turn it on |
| Short backup retention (1 day) | The final snapshot covers a destroy, and it isn't in daily use yet | 7 days or more |
| No ALB access logs | Avoids an extra bucket and cost | Send the logs to S3 |
| Tasks run in public subnets with a public IP | Avoids a NAT gateway, which costs around £30 a month | Private subnets with NAT or VPC endpoints |
| The pipeline role has AdministratorAccess | Kept simple while I was building | A least-privilege policy, and a separate read-only role for plan |

Cost was something I kept in mind throughout. The whole stack costs roughly £1.50 a day while it is running, and with the destroy pipeline I only pay for it when I need it. The bootstrap layer that stays up costs only pennies a month. Cognito, the alarms and Grafana Cloud fit inside their free tiers, and the login emails cost pennies.

---

## Future improvements

- An automatic shutdown, in case I forget to run the Destroy pipeline
- Reminders and repeating calendar events
- ECS autoscaling
- A least-privilege IAM policy, and a read-only role for the plan pipeline
- Running the tasks in private subnets, using VPC endpoints instead of a public IP