from dify_plugin import DifyPluginEnv, Plugin

# A video may take several minutes; Dify ends a call that says nothing for longer than this.
plugin = Plugin(DifyPluginEnv(MAX_REQUEST_TIMEOUT=600))

if __name__ == "__main__":
    plugin.run()
