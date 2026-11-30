import subprocess
import threading

from burp.api.montoya import MontoyaApi
from java.awt import BorderLayout, Dimension
from javax.swing import (
    BoxLayout,
    BorderFactory,
    JButton,
    JLabel,
    JPanel,
    JScrollPane,
    JSpinner,
    JTextArea,
    JTextField,
    SpinnerNumberModel,
)


class BurpExtender:
    def registerExtenderCallbacks(self, callbacks):
        callbacks.setExtensionName("meshmash")


def load(montoya_api):
    MeshMashExtension(montoya_api)


class MeshMashExtension:
    def __init__(self, montoya_api):
        self.api = montoya_api
        panel = JPanel(BorderLayout())
        panel.setBorder(BorderFactory.createEmptyBorder(10, 10, 10, 10))

        controls = JPanel()
        controls.setLayout(BoxLayout(controls, BoxLayout.X_AXIS))

        self.target = JTextField("", 28)
        self.domain = JTextField("", 16)
        self.depth = JSpinner(SpinnerNumberModel(3, 0, 10, 1))
        self.run_button = JButton("Run meshmash", actionPerformed=self.run)
        self.open_button = JButton("Open map", actionPerformed=self.open_map)

        controls.add(JLabel("Target "))
        controls.add(self.target)
        controls.add(JLabel("  Extra domain "))
        controls.add(self.domain)
        controls.add(JLabel("  Depth "))
        controls.add(self.depth)
        controls.add(self.run_button)
        controls.add(self.open_button)

        self.output = JTextArea()
        self.output.setEditable(False)
        self.output.setLineWrap(True)
        self.output.setWrapStyleWord(True)

        panel.add(controls, BorderLayout.NORTH)
        panel.add(JScrollPane(self.output), BorderLayout.CENTER)
        panel.setPreferredSize(Dimension(900, 600))

        self.panel = panel
        montoya_api.userInterface().registerSuiteTab("meshmash", panel)
        self.output.text = "Install meshmash, enter an authorized target, and run."

    def run(self, event):
        target = self.target.text.strip()
        if not target:
            self.output.text = "Enter an authorized target URL."
            return
        extra_domain = self.domain.text.strip()
        depth = int(self.depth.value)
        command = ["meshmash", target, "--depth", str(depth), "--out", "map.json"]
        if extra_domain:
            command.extend(["--domain", extra_domain])

        self.run_button.enabled = False
        self.output.text = "Running:\n" + " ".join(command)
        threading.Thread(target=self.run_process, args=(command,)).start()

    def run_process(self, command):
        try:
            process = subprocess.Popen(
                command,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                universal_newlines=True,
            )
            output = process.communicate()[0]
            status = process.returncode
            self.output.text = output + "\nExit code: " + str(status)
        except Exception as exc:
            self.output.text = "Unable to run meshmash: " + str(exc)
        finally:
            self.run_button.enabled = True

    def open_map(self, event):
        from java.awt import Desktop
        from java.io import File

        try:
            Desktop.getDesktop().browse(File("map.html").toURI())
        except Exception as exc:
            self.output.text = "Could not open map.html: " + str(exc)
