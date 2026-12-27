---
title: "{{ replaceRE "^[0-9]{4}-[0-9]{2}-[0-9]{2}-" "" .Name | replaceRE "-" " " | title }}"
date: {{ .Date }}
description: ""
tags: []
draft: true
---
