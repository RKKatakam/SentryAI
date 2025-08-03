import asyncio
import json
from typing import Optional
import click
from command_processor import CommandProcessor
from grafana_client import GrafanaClient
from llm_analyzer import LLMAnalyzer
import logging
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.text import Text

console = Console()

class CLIManager:
    def __init__(self):
        self.grafana_client = GrafanaClient()
        self.llm_analyzer = LLMAnalyzer()
        self.command_processor = CommandProcessor(self.grafana_client, self.llm_analyzer)
    
    async def process_command(self, command: str, output_format: str = 'pretty'):
        """Process a single command and display results"""
        result = await self.command_processor.process_command(command)
        self._display_result(result, output_format)
    
    async def interactive_shell(self):
        """Start an interactive shell for entering commands"""
        console.print("\n[bold blue]Enterprise Failure Detection System[/]")
        console.print("Type 'exit' or 'quit' to exit\n")
        
        while True:
            try:
                command = console.input("[bold green]>> [/]")
                
                if command.lower() in ('exit', 'quit'):
                    break
                    
                if not command.strip():
                    continue
                    
                # Show a spinner while processing
                with console.status("[bold green]Processing command..."):
                    result = await self.command_processor.process_command(command)
                    self._display_result(result, 'pretty')
                    
            except KeyboardInterrupt:
                console.print("\nUse 'exit' or 'quit' to exit")
            except Exception as e:
                console.print(f"[red]Error: {str(e)}[/]")
    
    def _display_result(self, result: dict, output_format: str):
        """Display the result in the specified format"""
        if output_format.lower() == 'json':
            console.print_json(json.dumps(result, indent=2, default=str))
            return
            
        # Pretty print the result
        if result['status'] == 'error':
            console.print(f"[red]Error: {result.get('message', 'Unknown error')}[/]")
            return
            
        # Display basic info
        console.print(f"\n[bold]Command:[/] {result['command']}")
        console.print(f"[bold]Alerts Found:[/] {result['alerts_found']}\n")
        
        # Display analysis results
        if result.get('analysis'):
            for i, analysis in enumerate(result['analysis'], 1):
                self._display_analysis(analysis, i)
    
    def _display_analysis(self, analysis: dict, index: int):
        """Display a single analysis result"""
        alert = analysis.get('alert', {})
        analysis_text = analysis.get('analysis', '')
        
        # Create a panel for each alert analysis
        panel = Panel(
            analysis_text,
            title=f"[bold]Alert {index}[/] - {alert.get('name', 'Unnamed Alert')}",
            subtitle=f"State: {alert.get('state', 'unknown')}",
            border_style="blue"
        )
        console.print(panel)
        
        # Show alert details in a table
        if alert:
            table = Table(show_header=True, header_style="bold magenta", box=None)
            table.add_column("Field", style="dim")
            table.add_column("Value")
            
            for key, value in alert.items():
                if key != 'message':  # Already shown in the panel
                    table.add_row(key, str(value))
            
            if table.rows:
                console.print(table)
        
        console.print("\n" + "-" * 80 + "\n")

@click.group()
def cli():
    """Enterprise Failure Detection System CLI"""
    pass

@cli.command()
@click.argument('command', required=False)
@click.option('--format', '-f', 'output_format', 
              type=click.Choice(['pretty', 'json'], case_sensitive=False),
              default='pretty',
              help='Output format (pretty or json)')
def run(command: Optional[str], output_format: str):
    """Run a single command or start interactive mode"""
    manager = CLIManager()
    
    if command:
        asyncio.run(manager.process_command(command, output_format))
    else:
        asyncio.run(manager.interactive_shell())

if __name__ == '__main__':
    cli()
