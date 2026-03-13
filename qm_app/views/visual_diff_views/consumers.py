"""
WebSocket Consumer for Visual Diff Analysis
Handles real-time progress updates for visual diff operations
"""

import json
import logging
from channels.generic.websocket import AsyncWebsocketConsumer

logger = logging.getLogger(__name__)


class VisualDiffTaskConsumer(AsyncWebsocketConsumer):
    """WebSocket consumer for visual diff task progress updates"""

    async def connect(self):
        """Handle WebSocket connection"""
        self.task_id = self.scope['url_route']['kwargs']['task_id']
        self.room_group_name = f'visual_diff_task_{self.task_id}'

        try:
            # Check if channel layer is available
            if self.channel_layer is None:
                logger.error("Channel layer is not configured")
                await self.close()
                return

            # Join room group
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )

            await self.accept()
            logger.info(f"WebSocket connected for task: {self.task_id}")

            # Send initial connection message
            await self.send(text_data=json.dumps({
                'type': 'connection',
                'message': f'Connected to task {self.task_id}',
                'task_id': self.task_id
            }))
        except Exception as e:
            logger.error(f"Failed to connect WebSocket for task {self.task_id}: {str(e)}")
            await self.close()

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        try:
            # Leave room group if channel layer is available
            if self.channel_layer is not None:
                await self.channel_layer.group_discard(
                    self.room_group_name,
                    self.channel_name
                )
            logger.info(f"WebSocket disconnected for task: {self.task_id}")
        except Exception as e:
            logger.error(f"Error during WebSocket disconnect for task {self.task_id}: {str(e)}")

    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type', 'message')

            if message_type == 'ping':
                await self.send(text_data=json.dumps({
                    'type': 'pong',
                    'timestamp': text_data_json.get('timestamp')
                }))

        except json.JSONDecodeError:
            logger.error(f"Invalid JSON received: {text_data}")

    async def task_progress(self, event):
        """Handle task progress updates"""
        try:
            # Send message to WebSocket
            await self.send(text_data=json.dumps({
                'type': 'progress',
                'message': event['message'],
                'progress': event.get('progress'),
                'status': event.get('status', 'running'),
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send progress message: {str(e)}")

    async def task_complete(self, event):
        """Handle task completion"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'complete',
                'message': event['message'],
                'result': event.get('result'),
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send completion message: {str(e)}")

    async def task_error(self, event):
        """Handle task errors"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': event['message'],
                'error': event.get('error'),
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send error message: {str(e)}")

    async def analysis_report(self, event):
        """Handle analysis report"""
        try:
            logger.info(f"TaskConsumer received analysis_report for task {event['task_id']}")
            logger.info(f"Report data keys: {event['report'].keys() if event.get('report') else 'None'}")

            report = event['report']
            logger.info(f"Report groups - passed: {len(report.get('likely_passed_groups', []))}, failed: {len(report.get('likely_failed_groups', []))}")

            # Log test case counts
            total_test_cases = 0
            for group in report.get('likely_passed_groups', []):
                total_test_cases += len(group.get('test_cases', []))
            for group in report.get('likely_failed_groups', []):
                total_test_cases += len(group.get('test_cases', []))
            logger.info(f"Total test cases in report: {total_test_cases}")

            await self.send(text_data=json.dumps({
                'type': 'report',
                'report': event['report'],
                'task_id': event['task_id']
            }))
            logger.info(f"Sent report to WebSocket for task {event['task_id']}")
        except Exception as e:
            logger.error(f"Failed to send analysis report for task {event['task_id']}: {str(e)}", exc_info=True)


class VisualDiffGeneralConsumer(AsyncWebsocketConsumer):
    """General WebSocket consumer for visual diff operations"""

    async def connect(self):
        """Handle WebSocket connection"""
        self.room_group_name = 'visual_diff_general'

        try:
            # Check if channel layer is available
            if self.channel_layer is None:
                logger.error("Channel layer is not configured")
                await self.close()
                return

            # Join room group
            await self.channel_layer.group_add(
                self.room_group_name,
                self.channel_name
            )

            await self.accept()
            logger.info("WebSocket connected to visual diff general channel")
        except Exception as e:
            logger.error(f"Failed to connect WebSocket: {str(e)}")
            await self.close()

    async def disconnect(self, close_code):
        """Handle WebSocket disconnection"""
        try:
            # Leave room group if channel layer is available
            if self.channel_layer is not None:
                await self.channel_layer.group_discard(
                    self.room_group_name,
                    self.channel_name
                )
            logger.info("WebSocket disconnected from visual diff general channel")
        except Exception as e:
            logger.error(f"Error during WebSocket disconnect: {str(e)}")

    async def receive(self, text_data):
        """Handle messages from WebSocket"""
        try:
            text_data_json = json.loads(text_data)
            message_type = text_data_json.get('type', 'message')

            if message_type == 'join_task':
                task_id = text_data_json.get('task_id')
                if task_id:
                    # Join specific task group
                    task_group_name = f'visual_diff_task_{task_id}'
                    await self.channel_layer.group_add(
                        task_group_name,
                        self.channel_name
                    )
                    await self.send(text_data=json.dumps({
                        'type': 'joined',
                        'task_id': task_id,
                        'message': f'Joined task {task_id}'
                    }))

        except json.JSONDecodeError:
            logger.error(f"Invalid JSON received: {text_data}")

    async def task_progress(self, event):
        """Handle task progress updates"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'progress',
                'message': event['message'],
                'progress': event.get('progress'),
                'status': event.get('status', 'running'),
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send progress message in general consumer: {str(e)}")

    async def task_complete(self, event):
        """Handle task completion"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'complete',
                'message': event['message'],
                'result': event.get('result'),
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send completion message in general consumer: {str(e)}")

    async def task_error(self, event):
        """Handle task errors"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'error',
                'message': event['message'],
                'error': event.get('error'),
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send error message in general consumer: {str(e)}")

    async def notification(self, event):
        """Handle general notifications"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'notification',
                'message': event['message'],
                'level': event.get('level', 'info')
            }))
        except Exception as e:
            logger.error(f"Failed to send notification in general consumer: {str(e)}")

    async def analysis_report(self, event):
        """Handle analysis report"""
        try:
            await self.send(text_data=json.dumps({
                'type': 'report',
                'report': event['report'],
                'task_id': event['task_id']
            }))
        except Exception as e:
            logger.error(f"Failed to send analysis report in general consumer: {str(e)}")
