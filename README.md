## AI Coding Agent Harness
- Very minimal example to experiment with turning the current project folder to an isolated sandbox where an AI coding agent can work freely.

### High Level Idea
- The idea is extremely simple you send to the LLM a definition of the tools its allowed to use along with a task.
- The model responds with either a regular response or a tool call
- you parse the -hopefully structured- response and if there is any tool call you run it inside an isolate container
- the output is continously appended and fed back to maintain context
- the loop continues until the final response

### Security
- I basically setup a podman container with no network access (which makes it less useful but I have to think about it)
- Also setup a cap on memory and cpu usage, also setup a timeout so calls that hang are terminated

### Examples
<p align="center">
  <img src="./Images/fib.png"
       width="100%" 
       style="border-radius: 30px;"/>
</p>

<p align="center">
  <img src="./Images/mandelbrot.png"
       width="100%" 
       style="border-radius: 30px;"/>
</p>



### Usage

* Create the container
    * `python agent.py create`
* Run a task
    * `python agent.py run "Create a python script that plots the mandelbrot set and exports it as a png image"` 
* Drop into the container manually if you want to
    * `python agent.py attach`
* Delete the container 
    * `python agent.py kill`