---
title: Projects
description: "How I build this site and a look back at my work with Ansible and CloudQuery."
---

## This website {#current-projects}

After a long break from my old WordPress blog, I wanted a place where I could write a post in a text editor and publish it with a Git push. I [considered a few options](/post/2022-12-16-a-test/) and stuck with [Hugo](https://gohugo.io/).

I write in Markdown. Hugo turns those files into plain HTML. GitHub Actions checks the links and builds the site, and Cloudflare Workers serves the static files. I previously hosted the site on Amazon S3 and CloudFront and managed the infrastructure with Terraform.

## Past work {#past-projects}

### Application deployments

I used [Ansible](https://docs.ansible.com/) and Red Hat Ansible Automation Platform to automate application deployments for a client.

### CloudQuery

I worked with [CloudQuery](https://www.cloudquery.io/), Go, and PostgreSQL on a project that also involved Terraform and Kubernetes on Amazon EKS.
