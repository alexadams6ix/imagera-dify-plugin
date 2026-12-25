# Privacy

This describes the Dify plugin `imagera/imagera`. It is made by Imagera.

## What the plugin sends, and where

The plugin talks to Imagera only: `api.imagera.ai` for every request, `media.imagera.ai` for the files you attach, and `media.imagera.ai` and `cdn.imagera.ai` for the finished files. It sends nothing to analytics services or to anyone else.

A request carries:

- your Imagera API key, so Imagera knows whose balance pays;
- what you put into the tool: the prompt or text, the settings, and the pictures, videos or sounds you attach;
- the tag `dify`, which lets you see in your own usage what this plugin spent.

It does not send your name, your email address, your Dify account or the conversation around the tool call. If a prompt or a file holds personal data, that data is sent as part of it.

## What the plugin keeps

Nothing about you. It writes no log and no copy of your data. It keeps the public model list in memory for five minutes. Dify stores your API key as an encrypted credential, and Dify stores the finished files like any other file of a tool.

## What Imagera does with it

Imagera runs the request, with the help of the AI services that host the model you picked, and stores the request and its result in your Imagera account. The link to a file you attached opens for 7 days. A link to a finished file opens without signing in, so share it only with people who may see the file. How long data is kept, how to have it deleted and which services are involved is in the Imagera privacy policy: https://imagera.ai/privacy

Questions: support@imagera.ai
